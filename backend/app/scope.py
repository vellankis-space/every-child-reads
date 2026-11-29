"""Role/scope resolution: which part of the hierarchy a persona may see."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Classroom, Mandal, School, ScopeType, Student, User

HIERARCHY = ["district", "mandal", "school", "classroom"]


@dataclass(frozen=True)
class Scope:
    type: str
    id: int | None  # None for "all"

    @property
    def is_all(self) -> bool:
        return self.type == ScopeType.all.value


def user_scope(user: User) -> Scope:
    return Scope(user.scope_type, user.scope_id)


def classroom_ids_in_scope(db: Session, scope: Scope) -> list[int] | None:
    """Return classroom ids visible from ``scope`` (None means unrestricted)."""
    if scope.is_all:
        return None
    stmt = select(Classroom.id)
    if scope.type == ScopeType.classroom.value:
        stmt = stmt.where(Classroom.id == scope.id)
    elif scope.type == ScopeType.school.value:
        stmt = stmt.where(Classroom.school_id == scope.id)
    elif scope.type == ScopeType.mandal.value:
        stmt = stmt.join(School).where(School.mandal_id == scope.id)
    elif scope.type == ScopeType.district.value:
        stmt = stmt.join(School).join(Mandal).where(Mandal.district_id == scope.id)
    else:  # pragma: no cover - defensive
        raise ValueError(f"unknown scope type {scope.type}")
    return list(db.scalars(stmt))


def _ancestors(db: Session, scope: Scope) -> dict[str, int]:
    """Map of hierarchy level -> id for the entity and all of its ancestors."""
    out: dict[str, int] = {}
    if scope.is_all or scope.id is None:
        return out
    if scope.type == "classroom":
        c = db.get(Classroom, scope.id)
        if c is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "classroom not found")
        out["classroom"] = c.id
        scope = Scope("school", c.school_id)
    if scope.type == "school":
        s = db.get(School, scope.id)
        if s is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "school not found")
        out["school"] = s.id
        scope = Scope("mandal", s.mandal_id)
    if scope.type == "mandal":
        m = db.get(Mandal, scope.id)
        if m is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "mandal not found")
        out["mandal"] = m.id
        scope = Scope("district", m.district_id)
    if scope.type == "district":
        out["district"] = scope.id
    return out


def assert_scope_visible(db: Session, user: User, requested: Scope) -> None:
    """Raise 403 unless ``requested`` is the user's own scope or lies beneath it."""
    own = user_scope(user)
    if own.is_all:
        return
    chain = _ancestors(db, requested)
    if chain.get(own.type) != own.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "outside your scope")


def assert_student_visible(db: Session, user: User, student: Student) -> None:
    assert_scope_visible(db, user, Scope("classroom", student.classroom_id))


def default_scope_for(user: User) -> Scope:
    """Where a persona's dashboard opens by default."""
    return user_scope(user)
