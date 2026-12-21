"""Dev/authoring server. The shipped Ren'Py game does not call this."""
import os
import sys
from collections import Counter

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import dialogue_engine as de
from engine import npc_data
from engine import state as st
from engine import effects_engine as fx
from server.database import Base, db_engine, get_db
from server import models

Base.metadata.create_all(bind=db_engine)

app = FastAPI(title="Friendship Game — Dev Tools", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/")
def health():
    return {"status": "ok", "note": "dev tooling only; the game runs without this"}


# ---------- authoring ----------

@app.get("/authoring/chapters")
def list_chapters():
    directory = de.CHAPTERS_DIR
    out = []
    for filename in sorted(os.listdir(directory)):
        if filename.endswith(".json") and filename != "npcs.json":
            cid = filename[:-5]
            chapter = de.load_chapter(cid, use_cache=False)
            out.append({
                "chapter_id": cid,
                "title": chapter.get("title"),
                "focus": chapter.get("focus"),
                "scenes": len(chapter.get("scenes", [])),
                "choices": sum(len(s.get("choices", [])) for s in chapter.get("scenes", [])),
                "problems": len(de.validate_chapter(chapter)),
            })
    return out


@app.get("/authoring/validate/{chapter_id}")
def validate(chapter_id: str):
    chapter = de.load_chapter(chapter_id, use_cache=False)
    return {"chapter_id": chapter_id, "problems": de.validate_chapter(chapter)}


@app.get("/authoring/validate-npcs")
def validate_npcs():
    return {"problems": npc_data.validate_npcs(force := True) if False else npc_data.validate_npcs()}


@app.get("/authoring/npcs")
def npcs():
    loaded = npc_data.load_npcs(force=True)
    return [npc_data.compatibility_report(k, loaded) for k in loaded]


@app.get("/authoring/skill-coverage/{chapter_id}")
def skill_coverage(chapter_id: str):
    """
    Which of the 11 skills does this chapter actually train? A skill with zero
    coverage is a design objective the game never teaches.
    """
    from engine.constants import SKILLS, STYLE_SKILL_XP
    chapter = de.load_chapter(chapter_id, use_cache=False)
    counts = Counter()
    for scene in chapter["scenes"]:
        for choice in scene.get("choices", []):
            for skill in (choice.get("effects", {}).get("skills") or {}):
                counts[skill] += 1
            for skill in STYLE_SKILL_XP.get(choice.get("style"), {}):
                counts[skill] += 1
    return {
        "chapter_id": chapter_id,
        "trained": dict(counts),
        "never_trained": [s for s in SKILLS if s not in counts],
    }


# ---------- telemetry ----------

class SessionCreate(BaseModel):
    participant_code: str
    age_band: Optional[str] = None
    notes: Optional[str] = None


@app.post("/telemetry/session")
def create_session(body: SessionCreate, db: Session = Depends(get_db)):
    row = models.PlaytestSession(**body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"session_id": row.id}


class ChoiceLogIn(BaseModel):
    session_id: int
    chapter_id: str
    scene_id: str
    choice_id: str
    style: Optional[str] = None
    seconds_to_decide: Optional[int] = None


@app.post("/telemetry/choice")
def log_choice(body: ChoiceLogIn, db: Session = Depends(get_db)):
    db.add(models.ChoiceLog(**body.model_dump()))
    db.commit()
    return {"ok": True}


class SnapshotIn(BaseModel):
    session_id: int
    chapter_id: str
    goals_met: List[str] = []
    game_state: Dict[str, Any] = {}


@app.post("/telemetry/snapshot")
def snapshot(body: SnapshotIn, db: Session = Depends(get_db)):
    db.add(models.SessionSnapshot(**body.model_dump()))
    db.commit()
    return {"ok": True}


@app.get("/telemetry/style-distribution")
def style_distribution(db: Session = Depends(get_db)):
    """
    What styles are players actually choosing? If real playtesters overwhelmingly
    pick passive options, that's the finding the whole project exists to act on.
    """
    rows = db.query(models.ChoiceLog).all()
    counts = Counter(r.style for r in rows if r.style)
    total = sum(counts.values()) or 1
    return {
        "total_choices": total,
        "by_style": {k: {"count": v, "pct": round(100 * v / total, 1)}
                     for k, v in counts.most_common()},
    }


@app.get("/telemetry/scene-choices/{chapter_id}/{scene_id}")
def scene_choices(chapter_id: str, scene_id: str, db: Session = Depends(get_db)):
    rows = db.query(models.ChoiceLog).filter_by(chapter_id=chapter_id, scene_id=scene_id).all()
    counts = Counter(r.choice_id for r in rows)
    return {"scene_id": scene_id, "n": len(rows), "picks": dict(counts)}


# ---------- accounts ----------
import hashlib
import hmac
import secrets
import time
import base64
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

bearer = HTTPBearer()

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
TOKEN_SECONDS = 60 * 60 * 24 * 7

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return "%s$%s" % (salt, digest.hex())

def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    again = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return hmac.compare_digest(again.hex(), digest)

def make_token(user_id: int) -> str:
    payload = "%d:%d" % (user_id, int(time.time()) + TOKEN_SECONDS)
    sig = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(("%s:%s" % (payload, sig)).encode()).decode()

def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try: 
        token = creds.credentials
        user_id, expires, sig = base64.urlsafe_b64decode(token).decode().split(":")
        payload = "%s:%s" % (user_id, expires)
        good = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good) or int(expires) < time.time():
            raise ValueError
    except Exception:
        raise HTTPException(status_code=401, detail="Please log in again")
    user = db.get(models.User, int(user_id))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in again")
    return user

class AccountIn(BaseModel):
    username: str
    password: str

@app.post("/register")
def register(body: AccountIn, db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    if len(username) < 3 or len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Username needs 3+ characters, password 6+")
    if db.query(models.User).filter_by(username=username).first():
        raise HTTPException(status_code=409, detail="That username is taken")
    user = models.User(username=username, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return {"token": make_token(user.id), "username": user.username}

@app.post("/login")
def login(body: AccountIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(username=body.username.strip().lower()).first()
    if not user or not check_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    return {"token": make_token(user.id), "username": user.username}

# ------------ cloud saves (one per user per slot) ---------------
class SaveIn(BaseModel):
    slot: str = "auto"
    game_state: Dict[str, Any]


@app.post("/saves")
def put_save(body: SaveIn, user=Depends(current_user), db: Session = Depends(get_db)):
    problems = st.validate_state(body.game_state)
    if problems:
        raise HTTPException(status_code=400, detail={"state_problems": problems})
    row = db.query(models.CloudSave).filter_by(user_id=user.id, slot=body.slot).first()
    if row:
        row.game_state = body.game_state
    else:
        db.add(models.CloudSave(user_id=user.id, slot=body.slot, game_state=body.game_state))
    db.commit()
    return {"ok": True}


@app.get("/saves/{slot}")
def get_save(slot: str, user=Depends(current_user), db: Session = Depends(get_db)):
    row = db.query(models.CloudSave).filter_by(user_id=user.id, slot=slot).first()
    if not row:
        raise HTTPException(status_code=404, detail="No save")
    return row.game_state