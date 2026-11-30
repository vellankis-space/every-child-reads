"""Roll-up dashboards for every level of the hierarchy (District -> Mandal -> School -> Class)."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from ..content import get_content
from ..deps import DbDep, UserDep
from ..models import (
    Assessment,
    AssessmentCycle,
    AssessmentResult,
    AssessmentStatus,
    Classroom,
    District,
    Mandal,
    School,
    Student,
)
from ..scope import HIERARCHY, Scope, assert_scope_visible, classroom_ids_in_scope, user_scope
from ..serializers import name_of
from .cycles import current_cycle, cycle_json

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

UNASSESSED = "unassessed"


@dataclass
class Latest:
    level: str
    wcpm: float | None
    accuracy: float | None
    date: str | None
    assessment_id: int


def _latest_per_student(db, student_ids: list[int], lang: str, cycle_id: int | None) -> dict[int, Latest]:
    if not student_ids:
        return {}
    stmt = (
        select(Assessment.student_id, AssessmentResult, Assessment.created_at, Assessment.id)
        .join(AssessmentResult, AssessmentResult.assessment_id == Assessment.id)
        .where(
            Assessment.student_id.in_(student_ids),
            Assessment.lang == lang,
            Assessment.status == AssessmentStatus.done.value,
        )
        .order_by(Assessment.created_at.asc())
    )
    if cycle_id is not None:
        stmt = stmt.where(Assessment.cycle_id == cycle_id)
    out: dict[int, Latest] = {}
    for sid, res, created, aid in db.execute(stmt):
        out[sid] = Latest(res.final_level, res.wcpm, res.accuracy, created.isoformat() if created else None, aid)
    return out


def _previous_cycle(db, cycle: AssessmentCycle | None) -> AssessmentCycle | None:
    if cycle is None:
        return None
    return db.scalars(
        select(AssessmentCycle)
        .where(AssessmentCycle.starts_on < cycle.starts_on)
        .order_by(AssessmentCycle.starts_on.desc())
        .limit(1)
    ).first()


def _children_units(db, scope: Scope) -> list[tuple[str, int, dict, list[int]]]:
    """(unit_type, id, name, classroom_ids) for each child unit of the scope."""
    units: list[tuple[str, int, dict, list[int]]] = []
    if scope.is_all:
        for d in db.scalars(select(District).order_by(District.id)):
            units.append(("district", d.id, name_of(d), classroom_ids_in_scope(db, Scope("district", d.id)) or []))
    elif scope.type == "district":
        for m in db.scalars(select(Mandal).where(Mandal.district_id == scope.id).order_by(Mandal.id)):
            units.append(("mandal", m.id, name_of(m), classroom_ids_in_scope(db, Scope("mandal", m.id)) or []))
    elif scope.type == "mandal":
        for s in db.scalars(select(School).where(School.mandal_id == scope.id).order_by(School.id)):
            units.append(("school", s.id, name_of(s), classroom_ids_in_scope(db, Scope("school", s.id)) or []))
    elif scope.type == "school":
        for c in db.scalars(
            select(Classroom).where(Classroom.school_id == scope.id).order_by(Classroom.grade, Classroom.section)
        ):
            units.append(
                ("classroom", c.id, {"te": f"{c.grade}-{c.section} తరగతి", "en": f"Class {c.grade}-{c.section}"}, [c.id])
            )
    return units


def _breadcrumb(db, scope: Scope) -> list[dict]:
    chain: list[dict] = []
    if scope.is_all:
        return [{"type": "all", "id": None, "name": {"te": "రాష్ట్రం", "en": "State"}}]
    cur = scope
    while cur is not None and cur.id is not None:
        if cur.type == "classroom":
            c = db.get(Classroom, cur.id)
            chain.append(
                {
                    "type": "classroom",
                    "id": c.id,
                    "name": {"te": f"{c.grade}-{c.section} తరగతి", "en": f"Class {c.grade}-{c.section}"},
                }
            )
            cur = Scope("school", c.school_id)
        elif cur.type == "school":
            s = db.get(School, cur.id)
            chain.append({"type": "school", "id": s.id, "name": name_of(s)})
            cur = Scope("mandal", s.mandal_id)
        elif cur.type == "mandal":
            m = db.get(Mandal, cur.id)
            chain.append({"type": "mandal", "id": m.id, "name": name_of(m)})
            cur = Scope("district", m.district_id)
        elif cur.type == "district":
            d = db.get(District, cur.id)
            chain.append({"type": "district", "id": d.id, "name": name_of(d)})
            cur = None
        else:
            cur = None
    return list(reversed(chain))


def _mark_in_scope(chain: list[dict], user) -> list[dict]:
    """Flag crumbs the user may open; ancestors above their own scope would only 403."""
    own = user_scope(user)
    floor = -1 if own.is_all else HIERARCHY.index(own.type)
    for b in chain:
        b["in_scope"] = b["type"] == "all" or HIERARCHY.index(b["type"]) >= floor
    return chain


def _summarise(students: list[Student], latest: dict[int, Latest], previous: dict[int, Latest]) -> dict:
    levels = get_content().levels
    dist: dict[str, int] = {lvl: 0 for lvl in levels.ladder}
    dist[UNASSESSED] = 0
    at_grade = 0
    assessed = 0
    wcpms: list[float] = []
    up = same = down = 0
    for s in students:
        cur = latest.get(s.id)
        if cur is None:
            dist[UNASSESSED] += 1
            continue
        assessed += 1
        dist[cur.level] = dist.get(cur.level, 0) + 1
        if levels.order(cur.level) >= levels.order(levels.expected_for_grade(s.classroom.grade)):
            at_grade += 1
        if cur.wcpm is not None:
            wcpms.append(cur.wcpm)
        prev = previous.get(s.id)
        if prev is not None:
            delta = levels.order(cur.level) - levels.order(prev.level)
            up += delta > 0
            same += delta == 0
            down += delta < 0
    total = len(students)
    return {
        "students_total": total,
        "assessed": assessed,
        "unassessed": total - assessed,
        "at_grade_level": at_grade,
        "pct_at_grade_level": round(100 * at_grade / assessed) if assessed else None,
        "pct_assessed": round(100 * assessed / total) if total else None,
        "mean_wcpm": round(sum(wcpms) / len(wcpms), 1) if wcpms else None,
        "distribution": dist,
        "movement": {"up": up, "same": same, "down": down, "compared": up + same + down},
    }


def _resolve_scope(db, user, scope_type: str | None, scope_id: int | None) -> Scope:
    if scope_type is None:
        return user_scope(user)
    scope = Scope(scope_type, scope_id)
    if scope.type != "all" and scope.id is None:
        raise HTTPException(422, "scope_id required")
    if scope.type not in {"all", "district", "mandal", "school", "classroom"}:
        raise HTTPException(422, "bad scope_type")
    assert_scope_visible(db, user, scope)
    return scope


def _students_in(db, classroom_ids: list[int] | None) -> list[Student]:
    stmt = select(Student).join(Classroom).order_by(Classroom.grade, Classroom.section, Student.roll_no, Student.id)
    if classroom_ids is not None:
        if not classroom_ids:
            return []
        stmt = stmt.where(Student.classroom_id.in_(classroom_ids))
    return list(db.scalars(stmt))


@router.get("/summary")
def summary(
    db: DbDep,
    user: UserDep,
    scope_type: str | None = Query(default=None),
    scope_id: int | None = Query(default=None),
    cycle_id: int | None = Query(default=None),
    lang: str = Query(default="te", pattern="^(te|en)$"),
) -> dict:
    scope = _resolve_scope(db, user, scope_type, scope_id)
    cycle = db.get(AssessmentCycle, cycle_id) if cycle_id else current_cycle(db)
    prev_cycle = _previous_cycle(db, cycle)
    classroom_ids = classroom_ids_in_scope(db, scope)
    students = _students_in(db, classroom_ids)
    ids = [s.id for s in students]
    latest = _latest_per_student(db, ids, lang, cycle.id if cycle else None)
    previous = _latest_per_student(db, ids, lang, prev_cycle.id if prev_cycle else None) if prev_cycle else {}

    units_out = []
    for utype, uid, uname, cids in _children_units(db, scope):
        cset = set(cids)
        unit_students = [s for s in students if s.classroom_id in cset]
        units_out.append({"type": utype, "id": uid, "name": uname, **_summarise(unit_students, latest, previous)})

    children = []
    if scope.type == "classroom":
        levels = get_content().levels
        for s in students:
            cur = latest.get(s.id)
            prev = previous.get(s.id)
            children.append(
                {
                    "id": s.id,
                    "name": name_of(s),
                    "roll_no": s.roll_no,
                    "level": cur.level if cur else None,
                    "wcpm": cur.wcpm if cur else None,
                    "accuracy": cur.accuracy if cur else None,
                    "date": cur.date if cur else None,
                    "assessment_id": cur.assessment_id if cur else None,
                    "previous_level": prev.level if prev else None,
                    "delta": (levels.order(cur.level) - levels.order(prev.level)) if cur and prev else None,
                    "expected_level": levels.expected_for_grade(s.classroom.grade),
                }
            )

    matrix: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for s in students:
        cur, prev = latest.get(s.id), previous.get(s.id)
        if cur and prev:
            matrix[prev.level][cur.level] += 1

    return {
        "scope": {"type": scope.type, "id": scope.id},
        "breadcrumb": _mark_in_scope(_breadcrumb(db, scope), user),
        "lang": lang,
        "cycle": cycle_json(cycle) if cycle else None,
        "previous_cycle": cycle_json(prev_cycle) if prev_cycle else None,
        "kpis": _summarise(students, latest, previous),
        "units": units_out,
        "children": children,
        "movement_matrix": {k: dict(v) for k, v in matrix.items()},
        "ladder": get_content().levels.ladder,
        "colors": get_content().level_colors(),
        "demo_data": True,
    }


@router.get("/export.csv")
def export_csv(
    db: DbDep,
    user: UserDep,
    scope_type: str | None = Query(default=None),
    scope_id: int | None = Query(default=None),
    cycle_id: int | None = Query(default=None),
    lang: str = Query(default="te", pattern="^(te|en)$"),
) -> Response:
    scope = _resolve_scope(db, user, scope_type, scope_id)
    cycle = db.get(AssessmentCycle, cycle_id) if cycle_id else current_cycle(db)
    students = _students_in(db, classroom_ids_in_scope(db, scope))
    latest = _latest_per_student(db, [s.id for s in students], lang, cycle.id if cycle else None)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        ["student_id", "name", "school", "class", "roll_no", "lang", "cycle", "level", "wcpm", "accuracy", "date"]
    )
    for s in students:
        cur = latest.get(s.id)
        w.writerow(
            [
                s.id,
                s.name_en,
                s.classroom.school.name_en,
                f"{s.classroom.grade}-{s.classroom.section}",
                s.roll_no,
                lang,
                cycle.name if cycle else "",
                cur.level if cur else UNASSESSED,
                cur.wcpm if cur else "",
                cur.accuracy if cur else "",
                cur.date if cur else "",
            ]
        )
    if not students and scope.type != "all":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no students in scope")
    return Response(
        buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="ecr-{scope.type}-{scope.id or "all"}-{lang}.csv"'},
    )
