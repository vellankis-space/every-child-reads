"""Assessments: create (audio upload -> job), poll, teacher item marks, override, audio, sheet."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select

from ..audit import audit
from ..config import get_settings
from ..content import get_content
from ..deps import DbDep, UserDep
from ..jobs import get_queue
from ..models import (
    Assessment,
    AssessmentResult,
    AssessmentStatus,
    Mode,
    Passage,
    PassageStatus,
    Student,
    as_utc,
)
from ..recommend.pdf import render_sheet_pdf
from ..recommend.sheet import build_sheet
from ..schemas import ItemMarksIn, OverrideIn
from ..scope import assert_student_visible
from ..scoring.clips import snippet_bounds
from ..serializers import assessment_json, name_of, passage_json, word_json
from ..services import audio_expiry, finalize_item_check, suggest_start_level
from ..speech.audio import load_wav
from .cycles import current_cycle

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assessments", tags=["assessments"])

STATUS_RANK = {PassageStatus.approved.value: 0, PassageStatus.seed.value: 1, PassageStatus.custom.value: 2}


def pick_passages(db, lang: str, level: str, student_id: int | None = None) -> list[Passage]:
    stmt = select(Passage).where(
        Passage.lang == lang, Passage.level == level, Passage.status != PassageStatus.archived.value
    )
    passages = list(db.scalars(stmt))
    used: set[int] = set()
    if student_id is not None:
        used = set(db.scalars(select(Assessment.passage_id).where(Assessment.student_id == student_id)).all())
    passages.sort(key=lambda p: (p.id in used, STATUS_RANK.get(p.status, 9), p.id))
    return passages


def _previous_level(db, a: Assessment) -> str | None:
    stmt = (
        select(AssessmentResult)
        .join(Assessment)
        .where(
            Assessment.student_id == a.student_id,
            Assessment.lang == a.lang,
            Assessment.status == AssessmentStatus.done.value,
            Assessment.id != a.id,
            Assessment.created_at < a.created_at,
        )
        .order_by(Assessment.created_at.desc())
        .limit(1)
    )
    res = db.scalars(stmt).first()
    return res.final_level if res else None


def _next_passage_id(db, a: Assessment) -> int | None:
    if a.result is None or a.result.suggestion is None:
        return None
    levels = get_content().levels
    target = levels.next_up(a.level_attempted) if a.result.suggestion == "up" else levels.next_down(a.level_attempted)
    if not target or target == "beginner":
        return None
    candidates = pick_passages(db, a.lang, target, a.student_id)
    return candidates[0].id if candidates else None


def _load(db, assessment_id: int, user) -> Assessment:
    a = db.get(Assessment, assessment_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "assessment not found")
    assert_student_visible(db, user, a.student)
    return a


@router.get("/suggest")
def suggest(db: DbDep, user: UserDep, student_id: int = Query(...), lang: str = Query(pattern="^(te|en)$")) -> dict:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student not found")
    assert_student_visible(db, user, student)
    s = suggest_start_level(db, student, lang)
    passages = pick_passages(db, lang, s["level"], student_id)
    return {**s, "passages": [passage_json(p) for p in passages], "passage_id": passages[0].id if passages else None}


@router.get("")
def list_assessments(db: DbDep, user: UserDep, student_id: int = Query(...)) -> list[dict]:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student not found")
    assert_student_visible(db, user, student)
    rows = db.scalars(
        select(Assessment).where(Assessment.student_id == student_id).order_by(Assessment.created_at.desc())
    ).all()
    return [assessment_json(a, include_words=False) for a in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_assessment(
    db: DbDep,
    user: UserDep,
    student_id: int = Form(...),
    passage_id: int = Form(...),
    lang: str = Form(pattern="^(te|en)$"),
    consent: bool = Form(...),
    research_consent: bool = Form(False),
    parent_assessment_id: int | None = Form(None),
    audio: UploadFile | None = File(None),
) -> dict:
    settings = get_settings()
    student = db.get(Student, student_id)
    passage = db.get(Passage, passage_id)
    if student is None or passage is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "student or passage not found")
    assert_student_visible(db, user, student)
    if passage.lang != lang:
        raise HTTPException(422, "passage language mismatch")
    if not consent:
        raise HTTPException(422, "consent is required")

    cycle = current_cycle(db)
    a = Assessment(
        student_id=student.id,
        passage_id=passage.id,
        cycle_id=cycle.id if cycle else None,
        lang=lang,
        level_attempted=passage.level,
        mode=passage.mode,
        consent=consent,
        research_consent=research_consent,
        parent_assessment_id=parent_assessment_id,
        created_by=user.id,
        status=AssessmentStatus.queued.value,
        progress="queued",
    )
    is_items = passage.mode == Mode.item_check.value
    if is_items and audio is None:  # tap-only letter check: straight to the teacher
        a.status, a.progress = AssessmentStatus.draft.value, "draft"
    db.add(a)
    db.flush()

    if audio is not None or not is_items:
        if audio is None:
            raise HTTPException(422, "audio is required for this passage")
        raw = await audio.read()
        try:
            clip = load_wav(raw)
        except Exception as exc:
            raise HTTPException(422, f"could not decode audio: {exc}") from exc
        if clip.duration < settings.min_audio_seconds:
            raise HTTPException(422, {"reason": "too_short", "seconds": round(clip.duration, 2)})
        max_s = settings.max_audio_seconds
        if is_items:
            max_s = max(max_s, get_content().protocol.recording.item_check_max_seconds + 15)
        if clip.duration > max_s:
            clip = clip.slice(0.0, max_s)
        if clip.rms() < settings.silence_rms_threshold:
            raise HTTPException(422, {"reason": "silence", "rms": round(clip.rms(), 5)})
        path = settings.audio_dir / f"assessment_{a.id}.wav"
        path.write_bytes(clip.to_wav_bytes())
        a.audio_path = str(path)
        a.audio_duration_s = round(clip.duration, 2)
        a.audio_expires_at = audio_expiry(research_consent)

    audit(
        db,
        user_id=user.id,
        action="assessment.create",
        entity="assessment",
        entity_id=a.id,
        detail={"student_id": student.id, "passage_id": passage.id, "lang": lang, "mode": passage.mode},
    )
    db.commit()
    if a.status == AssessmentStatus.queued.value:
        get_queue().submit(a.id)
    db.refresh(a)
    return assessment_json(a)


@router.post("/{assessment_id}/items")
def submit_item_marks(assessment_id: int, body: ItemMarksIn, db: DbDep, user: UserDep) -> dict:
    a = _load(db, assessment_id, user)
    if a.mode != Mode.item_check.value:
        raise HTTPException(409, "not an item-check assessment")
    expected = len(a.passage.tokens)
    if len(body.marks) != expected:
        raise HTTPException(422, f"expected {expected} marks")
    finalize_item_check(db, a, body.marks)
    audit(db, user_id=user.id, action="assessment.items", entity="assessment", entity_id=a.id)
    db.commit()
    db.refresh(a)
    return assessment_json(a, previous_level=_previous_level(db, a), next_passage_id=_next_passage_id(db, a))


@router.get("/{assessment_id}")
def get_assessment(assessment_id: int, db: DbDep, user: UserDep) -> dict:
    a = _load(db, assessment_id, user)
    return assessment_json(a, previous_level=_previous_level(db, a), next_passage_id=_next_passage_id(db, a))


@router.post("/{assessment_id}/override")
def override_level(assessment_id: int, body: OverrideIn, db: DbDep, user: UserDep) -> dict:
    a = _load(db, assessment_id, user)
    if a.result is None:
        raise HTTPException(409, "no result to override")
    levels = get_content().levels
    if body.level not in levels.levels:
        raise HTTPException(422, "unknown level")
    before = a.result.final_level
    a.result.teacher_override_level = None if body.level == a.result.level else body.level
    a.result.override_reason = body.reason or None
    audit(
        db,
        user_id=user.id,
        action="assessment.override",
        entity="assessment",
        entity_id=a.id,
        detail={"from": before, "to": body.level, "reason": body.reason},
    )
    db.commit()
    db.refresh(a)
    return assessment_json(a, previous_level=_previous_level(db, a), next_passage_id=_next_passage_id(db, a))


def _clip_or_410(a: Assessment):
    now = datetime.now(UTC)
    if not a.audio_path or (a.audio_expires_at and as_utc(a.audio_expires_at) < now):
        raise HTTPException(status.HTTP_410_GONE, "audio no longer retained")
    try:
        return load_wav(a.audio_path)
    except Exception as exc:
        raise HTTPException(status.HTTP_410_GONE, "audio unavailable") from exc


@router.get("/{assessment_id}/audio")
def get_audio(assessment_id: int, db: DbDep, user: UserDep) -> Response:
    a = _load(db, assessment_id, user)
    clip = _clip_or_410(a)
    return Response(clip.to_wav_bytes(), media_type="audio/wav")


@router.get("/{assessment_id}/snippet")
def get_snippet(assessment_id: int, db: DbDep, user: UserDep, index: int = Query(ge=0)) -> Response:
    a = _load(db, assessment_id, user)
    word = next((w for w in a.words if w.index == index), None)
    if word is None or word.start_s is None or word.end_s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no timing for this word")
    clip = _clip_or_410(a)
    bounds = snippet_bounds(((w.index, w.start_s, w.end_s) for w in a.words), index, clip.duration)
    if bounds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no timing for this word")
    part = clip.slice(*bounds)
    return Response(part.to_wav_bytes(), media_type="audio/wav")


def _sheet(db, a: Assessment):
    if a.result is None:
        raise HTTPException(409, "assessment has no result yet")
    r = a.result
    student = a.student
    classroom = student.classroom
    return build_sheet(
        lang=a.lang,
        content=get_content(),
        child_name=name_of(student),
        class_label=f"Class {classroom.grade}-{classroom.section}",
        school_name=name_of(classroom.school),
        final_level=r.final_level,
        passage_title=a.passage.title,
        passage_text=a.passage.text,
        words=[word_json(w) for w in a.words],
        patterns=r.patterns,
        stats={
            "wcpm": r.wcpm,
            "accuracy": r.accuracy,
            "words_correct": r.words_correct,
            "words_attempted": r.words_attempted,
        },
        when=(a.finished_at or a.created_at).date() if (a.finished_at or a.created_at) else None,
    )


@router.get("/{assessment_id}/sheet")
def get_sheet(assessment_id: int, db: DbDep, user: UserDep) -> dict:
    a = _load(db, assessment_id, user)
    return _sheet(db, a).to_json()


@router.get("/{assessment_id}/sheet.pdf")
def get_sheet_pdf(assessment_id: int, db: DbDep, user: UserDep) -> Response:
    a = _load(db, assessment_id, user)
    pdf = render_sheet_pdf(_sheet(db, a))
    audit(db, user_id=user.id, action="assessment.sheet_pdf", entity="assessment", entity_id=a.id)
    db.commit()
    filename = f"practice-sheet-{a.student.name_en.replace(' ', '_')}-{a.id}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
