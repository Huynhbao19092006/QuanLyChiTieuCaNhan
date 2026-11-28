from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError
from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer

from config import (
    SECRET_KEY,
    ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    OAUTH2_SCOPES,
)


pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
)


def hash_password(password: str) -> str:
    """Mã hóa mật khẩu trước khi lưu vào database."""
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Kiểm tra mật khẩu người dùng."""
    try:
        return pwd_context.verify(password, hashed_password)
    except (ValueError, TypeError):
        return False


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/token",
    scopes=OAUTH2_SCOPES,
)


def create_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta
        else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    })
    return jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
        username = payload.get("sub")
        scopes = payload.get("scopes", [])
        if (
            not isinstance(username, str)
            or not username.strip()
            or not isinstance(scopes, list)
            or not all(isinstance(scope, str) for scope in scopes)
        ):
            return None
        return payload
    except (InvalidTokenError, TypeError, ValueError):
        return None
