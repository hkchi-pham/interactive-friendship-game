"""Who can open what on the server. Run: python -m pytest tests/ -q
 
These tests use a temporary in-memory database, never your playtest.db.
"""
import base64
import hashlib
import hmac
import os
import sys
import time
 
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SECRET_KEY"] = "a-key-used-only-by-the-tests"
 
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
 
from server import database
 
# Swap the database before server.main is imported, because main creates tables on import.
database.db_engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=database.db_engine)
 
from engine import state as st
from server import auth
from server.main import app
from server.make_admin import set_admin
 
PASSWORD = "correct-horse"
ADMIN_PAGES = [
    "/authoring/chapters",
    "/authoring/validate/chapter_01",
    "/authoring/validate-npcs",
    "/authoring/npcs",
    "/authoring/skill-coverage/chapter_01",
    "/telemetry/style-distribution",
    "/telemetry/scene-choices/chapter_01/scene_01",
]
 
 
@pytest.fixture
def client():
    database.Base.metadata.drop_all(database.db_engine)
    database.Base.metadata.create_all(database.db_engine)
    auth.login_guard.reset()
    return TestClient(app)
 
 
def register(client, name, **extra):
    r = client.post("/register", json={"username": name, "password": PASSWORD, **extra})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}
 
 
def login(client, name, password):
    return client.post("/login", json={"username": name, "password": password}).status_code
 
 
def make_admin(name, remove=False):
    with database.SessionLocal() as db:
        return set_admin(db, name, remove)
 
 
def signed_token(user_id, expires, key):
    payload = "%d:%d" % (user_id, expires)
    sig = hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()
    token = base64.urlsafe_b64encode(("%s:%s" % (payload, sig)).encode()).decode()
    return {"Authorization": "Bearer " + token}
 
 
# ---------- admin pages ----------
 
@pytest.mark.parametrize("page", ADMIN_PAGES)
def test_logged_out_visitor_is_refused(client, page):
    assert client.get(page).status_code in (401, 403)   # which one depends on the FastAPI version
 
 
@pytest.mark.parametrize("page", ADMIN_PAGES)
def test_normal_player_is_refused(client, page):
    assert client.get(page, headers=register(client, "player")).status_code == 403
 
 
@pytest.mark.parametrize("page", ADMIN_PAGES)
def test_admin_is_let_in(client, page):
    headers = register(client, "boss")
    make_admin("boss")
    assert client.get(page, headers=headers).status_code == 200
 
 
def test_every_admin_route_is_in_the_list_above():
    """Fails if someone adds an /authoring page or a statistics page without testing it."""
    found = {r.path for r in app.routes
             if r.path.startswith(("/authoring/", "/telemetry/")) and "GET" in r.methods}
    listed = {p.replace("/chapter_01/scene_01", "/{chapter_id}/{scene_id}")
               .replace("/chapter_01", "/{chapter_id}") for p in ADMIN_PAGES}
    assert found == listed
 
 
def test_register_cannot_create_an_admin(client):
    headers = register(client, "sneaky", is_admin=True, admin=True, role="admin")
    assert client.get("/authoring/chapters", headers=headers).status_code == 403
 
 
def test_removing_an_admin_works_straight_away(client):
    headers = register(client, "boss")
    make_admin("boss")
    make_admin("boss", remove=True)
    assert client.get("/authoring/chapters", headers=headers).status_code == 403
 
 
def test_make_admin_needs_an_existing_account(client):
    assert "No account" in make_admin("nobody")
 
 
# ---------- tokens ----------
 
def test_fake_and_expired_tokens_fail(client):
    real = register(client, "boss")
    make_admin("boss")
    later, earlier = int(time.time()) + 3600, int(time.time()) - 1
    assert client.get("/authoring/chapters", headers=signed_token(1, later, auth.SECRET_KEY)).status_code == 200
    bad = [
        {"Authorization": "Bearer nonsense"},
        {"Authorization": real["Authorization"][:-8] + "AAAAAAA="},
        signed_token(1, later, "dev-only-change-me"),
        signed_token(1, earlier, auth.SECRET_KEY),
        signed_token(999, later, auth.SECRET_KEY),
    ]
    for headers in bad:
        assert client.get("/authoring/chapters", headers=headers).status_code == 401
        assert client.get("/saves/auto", headers=headers).status_code == 401
 
 
def test_the_old_public_key_is_never_used(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "KEY_FILE", str(tmp_path / "secret.key"))
    for value in ("", "dev-only-change-me"):
        monkeypatch.setenv("SECRET_KEY", value)
        key = auth.load_secret_key()
        assert len(key) == 64
        assert key == auth.load_secret_key()   # the same key after a restart
 
 
# ---------- password guessing ----------
 
def test_password_guesses_get_blocked(client):
    register(client, "player")
    for _ in range(5):
        assert login(client, "player", "wrong") == 401
    assert login(client, "player", "wrong") == 429
    assert login(client, "player", PASSWORD) == 429      # even the right one has to wait
    assert login(client, " PLAYER ", PASSWORD) == 429    # and spelling it differently won't help
 
 
def test_block_ends_after_the_wait(client, monkeypatch):
    register(client, "player")
    for _ in range(6):
        login(client, "player", "wrong")
    now = time.time()
    monkeypatch.setattr(auth.time, "time", lambda: now + auth.LoginGuard.WINDOW_SECONDS + 1)
    assert login(client, "player", PASSWORD) == 200
 
 
def test_blocking_one_player_leaves_others_alone(client):
    register(client, "player")
    register(client, "friend")
    for _ in range(6):
        login(client, "player", "wrong")
    assert login(client, "friend", PASSWORD) == 200
 
 
def test_correct_password_clears_the_count(client):
    register(client, "player")
    for _ in range(3):
        for _ in range(4):
            assert login(client, "player", "wrong") == 401
        assert login(client, "player", PASSWORD) == 200
 
 
def test_guessing_across_many_usernames_gets_blocked(client, monkeypatch):
    monkeypatch.setattr(auth.login_guard, "MAX_PER_ADDRESS", 8)
    for i in range(8):
        assert login(client, "name%d" % i, "wrong") == 401
    assert login(client, "name99", "wrong") == 429
 
 
# ---------- saves ----------
 
def test_players_cannot_see_or_change_each_others_saves(client):
    anna, ben = register(client, "anna"), register(client, "ben")
    annas, bens = st.new_game_state(), st.new_game_state()
    annas["flags"], bens["flags"] = {"owner_anna": True}, {"owner_ben": True}
 
    assert client.post("/saves", headers=anna, json={"game_state": annas}).status_code == 200
    assert client.get("/saves/auto", headers=ben).status_code == 404
    assert client.post("/saves", headers=ben, json={"game_state": bens}).status_code == 200
    assert client.get("/saves/auto", headers=anna).json() == annas
    assert client.get("/saves/auto", headers=ben).json() == bens
    assert client.get("/saves/auto").status_code in (401, 403)
 