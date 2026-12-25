import base64
import hashlib
import hmac
import os
import secrets
import threading
import time
 
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
 
from server import models
from server.database import get_db
 
bearer = HTTPBearer()
 
TOKEN_SECONDS = 60 * 60 * 24 * 7
OLD_PUBLIC_KEY = "dev-only-change-me"   # was in the public code, so never trust it
KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secret.key")
 
 
def load_secret_key() -> str:
    """Use the SECRET_KEY setting if there is one, else a random key kept in secret.key."""
    key = os.environ.get("SECRET_KEY", "")
    if key and key != OLD_PUBLIC_KEY:
        return key
    try:
        with open(KEY_FILE, "x") as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    with open(KEY_FILE) as f:
        key = f.read().strip()
    if len(key) < 32:
        raise RuntimeError("server/secret.key is damaged. Delete it and start the server again.")
    return key
 
 
SECRET_KEY = load_secret_key()
 
 
# ---------- passwords ----------
 
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return "%s$%s" % (salt, digest.hex())
 
 
def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    again = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return hmac.compare_digest(again.hex(), digest)
 
 
# ---------- tokens ----------
 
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
 
 
def require_admin(user=Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(models.Admin, user.id):
        raise HTTPException(status_code=403, detail="Admins only")
    return user
 
 
# ---------- limit on wrong passwords ----------
 
class LoginGuard:
    """
    Blocks repeated password guesses. Counts are kept in memory, so they reset
    when the server restarts and are not shared between several server processes.
    """
    WINDOW_SECONDS = 15 * 60
    MAX_PER_ACCOUNT = 5     # wrong tries on one username from one address
    MAX_PER_ADDRESS = 50    # wrong tries on any usernames from one address
 
    def __init__(self):
        self._tries = {}
        self._lock = threading.Lock()
 
    def start_attempt(self, username: str, address: str):
        """Count this try before the password is checked, so parallel guesses can't slip by."""
        now = time.time()
        with self._lock:
            self._tries = {
                key: recent for key, times in self._tries.items()
                if (recent := [t for t in times if now - t < self.WINDOW_SECONDS])
            }
            account_tries = self._tries.get((username, address), [])
            address_tries = self._tries.get(address, [])
            if len(account_tries) >= self.MAX_PER_ACCOUNT or len(address_tries) >= self.MAX_PER_ADDRESS:
                raise HTTPException(status_code=429, detail="Too many wrong passwords. Try again in 15 minutes.")
            self._tries[(username, address)] = account_tries + [now]
            self._tries[address] = address_tries + [now]
 
    def succeeded(self, username: str, address: str):
        """A correct password clears that account's count and takes back this try."""
        with self._lock:
            self._tries.pop((username, address), None)
            if self._tries.get(address):
                self._tries[address].pop()
 
    def reset(self):
        with self._lock:
            self._tries.clear()
 
 
login_guard = LoginGuard()
 