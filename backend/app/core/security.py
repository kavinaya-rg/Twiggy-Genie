
import os
from datetime import datetime, timedelta, timezone

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from dotenv import load_dotenv


load_dotenv()

password_hash = PasswordHash.recommended()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
CHECKOUT_TOKEN_EXPIRE_MINUTES = 5


if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is missing from .env")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:
    return password_hash.verify(
        plain_password,
        hashed_password
    )


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )


def create_checkout_confirmation_token(
    user_id: int,
    cart_id: int,
    fingerprint: str,
) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "purpose": "checkout_confirmation",
        "cart_id": cart_id,
        "fingerprint": fingerprint,
        "iat": now,
        "exp": now + timedelta(
            minutes=CHECKOUT_TOKEN_EXPIRE_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )


def verify_checkout_confirmation_token(
    token: str,
    user_id: int,
    cart_id: int,
    fingerprint: str,
) -> bool:
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
        )

        return (
            payload.get("sub") == str(user_id)
            and payload.get("purpose") == "checkout_confirmation"
            and payload.get("cart_id") == cart_id
            and payload.get("fingerprint") == fingerprint
        )

    except InvalidTokenError:
        return False
