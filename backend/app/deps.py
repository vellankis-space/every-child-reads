"""FastAPI dependencies: database session, PIN gate, current persona."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import get_db
from .models import User
from .security import PIN_COOKIE, SESSION_COOKIE, unsign

DbDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def require_pin(request: Request, settings: SettingsDep) -> None:
    payload = unsign(request.cookies.get(PIN_COOKIE), "pin", settings.session_max_age_seconds)
    if not payload or payload.get("ok") is not True:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "pin required")


def current_user(request: Request, db: DbDep, settings: SettingsDep) -> User:
    payload = unsign(request.cookies.get(SESSION_COOKIE), "session", settings.session_max_age_seconds)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "login required")
    user = db.get(User, int(payload.get("uid", 0)))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "login required")
    return user


UserDep = Annotated[User, Depends(current_user)]


def require_roles(*roles: str):
    def _check(user: UserDep) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient role")
        return user

    return _check
