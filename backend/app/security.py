"""Signed-cookie helpers for the demo PIN gate and persona sessions."""

from __future__ import annotations

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .config import get_settings

PIN_COOKIE = "ecr_pin"
SESSION_COOKIE = "ecr_session"


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().secret_key, salt=salt)


def sign(payload: dict, salt: str) -> str:
    return _serializer(salt).dumps(payload)


def unsign(token: str | None, salt: str, max_age: int | None = None) -> dict | None:
    if not token:
        return None
    try:
        return _serializer(salt).loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
