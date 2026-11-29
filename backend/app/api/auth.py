"""Demo PIN gate and persona switcher."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from ..audit import audit
from ..config import get_settings
from ..deps import DbDep, SettingsDep, UserDep, require_pin
from ..models import User
from ..schemas import PinIn
from ..security import PIN_COOKIE, SESSION_COOKIE, sign
from ..serializers import user_json

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookie(response: Response, name: str, value: str) -> None:
    s = get_settings()
    response.set_cookie(
        name,
        value,
        max_age=s.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=s.cookie_secure,
        path="/",
    )


@router.post("/pin")
def enter_pin(body: PinIn, response: Response, settings: SettingsDep) -> dict:
    if not hmac.compare_digest(body.pin.strip(), settings.demo_pin):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong pin")
    _set_cookie(response, PIN_COOKIE, sign({"ok": True}, "pin"))
    return {"ok": True}


@router.get("/personas", dependencies=[Depends(require_pin)])
def personas(db: DbDep) -> list[dict]:
    users = db.scalars(select(User).order_by(User.id)).all()
    return [user_json(u) for u in users]


@router.post("/login/{user_id}", dependencies=[Depends(require_pin)])
def login(user_id: int, response: Response, db: DbDep) -> dict:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "persona not found")
    _set_cookie(response, SESSION_COOKIE, sign({"uid": user.id}, "session"))
    audit(db, user_id=user.id, action="login", entity="user", entity_id=user.id)
    db.commit()
    return user_json(user)


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: UserDep, settings: SettingsDep) -> dict:
    d = user_json(user)
    d["demo_mode"] = settings.demo_mode
    return d
