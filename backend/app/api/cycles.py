"""Assessment cycles (terms / windows)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select

from ..audit import audit
from ..deps import DbDep, UserDep, require_roles
from ..models import AssessmentCycle
from ..schemas import CycleIn

router = APIRouter(prefix="/cycles", tags=["cycles"])


def cycle_json(c: AssessmentCycle) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "starts_on": c.starts_on.isoformat() if c.starts_on else None,
        "ends_on": c.ends_on.isoformat() if c.ends_on else None,
        "is_current": c.is_current,
    }


def current_cycle(db: DbDep) -> AssessmentCycle | None:
    cur = db.scalars(select(AssessmentCycle).where(AssessmentCycle.is_current.is_(True))).first()
    if cur:
        return cur
    return db.scalars(select(AssessmentCycle).order_by(AssessmentCycle.starts_on.desc())).first()


@router.get("")
def list_cycles(db: DbDep, _: UserDep) -> list[dict]:
    return [cycle_json(c) for c in db.scalars(select(AssessmentCycle).order_by(AssessmentCycle.starts_on))]


@router.post("", dependencies=[Depends(require_roles("admin", "deo", "meo", "hm"))])
def create_cycle(body: CycleIn, db: DbDep, user: UserDep) -> dict:
    if body.is_current:
        for c in db.scalars(select(AssessmentCycle)):
            c.is_current = False
    cycle = AssessmentCycle(
        name=body.name,
        starts_on=date.fromisoformat(body.starts_on),
        ends_on=date.fromisoformat(body.ends_on),
        is_current=body.is_current,
    )
    db.add(cycle)
    db.flush()
    audit(db, user_id=user.id, action="cycle.create", entity="cycle", entity_id=cycle.id)
    db.commit()
    return cycle_json(cycle)
