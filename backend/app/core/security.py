import datetime
import uuid
from typing import Any

import jwt
from app.core.config import settings
from pwdlib import PasswordHash

# Initialize password hashing using pwdlib (Argon2id by default)
password_hash_helper = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hash_helper.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash_helper.verify(password, hashed_password)

def validate_password_strength(password: str) -> None:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long")
    if len(password) > 128:
        raise ValueError("Password must be at most 128 characters long")

def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.datetime.now(datetime.UTC)
    expire = now + datetime.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "iss": "grc360",
        "aud": "grc360-app",
        "typ": "access"
    }

    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

def decode_and_verify_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            audience="grc360-app",
            issuer="grc360"
        )
        if payload.get("typ") != "access":
            raise jwt.InvalidTokenError("Invalid token type")
        return payload
    except jwt.PyJWTError as e:
        raise ValueError(f"Invalid token: {str(e)}") from e
