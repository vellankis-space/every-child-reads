"""Organisation hierarchy, classrooms and students (scoped to the persona)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from ..deps import DbDep, UserDep
from ..models import (
    Assessment,
    AssessmentResult,
    AssessmentStatus,
    Classroom,
    District,
    Mandal,
    School,
    Student,
)
from ..scope import Scope, assert_scope_visible, assert_student_visible, classroom_ids_in_scope, user_scope
from ..serializers import assessment_json, classroom_json, name_of, student_json
from ..services import suggest_start_level

router = APIRouter(tags=["orgs"])


@router.get("/orgs/tree")
def org_tree(db: DbDep, user: UserDep) -> dict:
    """Districts -> mandals -> schools -> classrooms visible to the persona."""
    visible = classroom_ids_in_scope(db, user_scope(user))
    classrooms = db.scalars(select(Classroom)).all()
    if visible is not None:
        vis = set(visible)
        classrooms = [c for c in classrooms if c.id in vis]
    counts = dict(db.execute(select(Student.classroom_id, func.count(Student.id)).group_by(Student.classroom_id)).all())
    schools: dict[int, dict] = {}
    for c in classrooms:
        s = schools.setdefault(
            c.school_id,
            {
                "type": "school",
                "id": c.school_id,
                "name": name_of(c.school),
                "mandal_id": c.school.mandal_id,
                "classrooms": [],
            },
        )
        s["classrooms"].append(classroom_json(c, counts.get(c.id, 0)))
    mandals: dict[int, dict] = {}
    for s in schools.values():
        m = db.get(Mandal, s["mandal_id"])
        node = mandals.setdefault(
            m.id, {"type": "mandal", "id": m.id, "name": name_of(m), "district_id": m.district_id, "schools": []}
        )
        node["schools"].append(s)
    districts: dict[int, dict] = {}
    for m in mandals.values():
        d = db.get(District, m["district_id"])
        node = districts.setdefault(d.id, {"type": "district", "id": d.id, "name": name_of(d), "mandals": []})
        node["mandals"].append(m)
    return {"scope": {"type": user.scope_type, "id": user.scope_id}, "districts": list(districts.values())}


@router.get("/classrooms")
def list_classrooms(db: DbDep, user: UserDep) -> list[dict]:
    visible = classroom_ids_in_scope(db, user_scope(user))
    stmt = select(Classroom).join(School).order_by(School.id, Classroom.grade, Classroom.section)
    if visible is not None:
        stmt = stmt.where(Classroom.id.in_(visible))
    counts = dict(db.execute(select(Student.classroom_id, func.count(Student.id)).group_by(Student.classroom_id)).all())
    return [classroom_json(c, counts.get(c.id, 0)) for c in db.scalars(stmt)]


def _latest_by_student(db: DbDep, student_ids: list[int]) -> dict[int, dict]:
    """Latest final level per language for each student."""
    if not student_ids:
        return {}
    stmt = (
        select(Assessment.student_id, Assessment.lang, AssessmentResult, Assessment.created_at)
        .join(AssessmentResult, AssessmentResult.assessment_id == Assessment.id)
        .where(Assessment.student_id.in_(student_ids), Assessment.status == AssessmentStatus.done.value)
        .order_by(Assessment.created_at.asc())
    )
    out: dict[int, dict] = {}
    for sid, lang, res, created in db.execute(stmt):
        out.setdefault(sid, {})[lang] = {
            "level": res.final_level,
            "wcpm": res.wcpm,
            "accuracy": res.accuracy,
            "date": created.isoformat() if created else None,
            "assessment_id": res.assessment_id,
        }
    return out


@router.get("/classrooms/{classroom_id}/students")
def classroom_students(classroom_id: int, db: DbDep, user: UserDep) -> dict:
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "classroom not found")
    assert_scope_visible(db, user, Scope("classroom", classroom_id))
    students = db.scalars(
        select(Student).where(Student.classroom_id == classroom_id).order_by(Student.roll_no, Student.id)
    ).all()
    latest = _latest_by_student(db, [s.id for s in students])
    return {
        "classroom": classroom_json(classroom, len(students)),
        "students": [student_json(s, latest.get(s.id)) for s in students],
    }


@router.get("/students/{student_id}")
def student_detail(student_id: int, db: DbDep, user: UserDep) -> dict:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student not found")
    assert_student_visible(db, user, student)
    history = db.scalars(
        select(Assessment).where(Assessment.student_id == student_id).order_by(Assessment.created_at.desc()).limit(20)
    ).all()
    latest = _latest_by_student(db, [student_id]).get(student_id)
    return {
        "student": student_json(student, latest),
        "history": [assessment_json(a, include_words=False) for a in history],
        "suggested": {lang: suggest_start_level(db, student, lang) for lang in ("te", "en")},
    }
