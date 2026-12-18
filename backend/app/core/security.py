from datetime import datetime, timedelta, timezone
from uuid import UUID
import jwt
from pwdlib import PasswordHash
from app.core.config import settings
_password_hash = PasswordHash.recommended()
def hash_password(password: str) -> str:
    return _password_hash.hash(password)
def verify_password(password: str, password_hash: str) -> bool:
    return _password_hash.verify(password, password_hash)
def create_access_token(user_id: UUID) -> str:
    if len(settings.jwt_secret_key) < 32:
        raise RuntimeError("Configure a random JWT secret of at least 32 characters.")
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=settings.access_token_expire_minutes), "type": "access"}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
def decode_access_token(token: str) -> UUID:
    if len(settings.jwt_secret_key) < 32:
        raise RuntimeError("JWT signing secret is not configured.")
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm], options={"require": ["sub", "iat", "exp"]})
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")
    return UUID(payload["sub"])
