from datetime import datetime, timedelta, timezone
import secrets
from jose import jwt
from pwdlib import PasswordHash
from app.config.settings import settings

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)

def create_access_token(subject: str, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "ver": token_version, "iat": now, "exp": expires, "jti": secrets.token_urlsafe(16)},
        settings.secret_key,
        algorithm=ALGORITHM,
    )
