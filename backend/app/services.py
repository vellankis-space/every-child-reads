"""Application services: run/persist an assessment, suggest a start level, retention sweep."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import audit
from .config import get_settings
from .content import get_content
from .db import SessionLocal
from .diagnosis import detect_patterns
from .models import (
    Assessment,
    AssessmentResult,
    AssessmentStatus,
    Passage,
    Student,
    WordResult,
)
from .recommend.tarl import activity_for, group_for
from .scoring import ScoringOutput, score_item_check, score_reading
from .scoring.merge import ScoredWord
from .speech.audio import load_wav
from .speech.registry import get_registry
from .text.tokenize import Token

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------------------
# Persistence helpers
# --------------------------------------------------------------------------------------


def passage_tokens(passage: Passage) -> list[Token]:
    return [Token.from_json(t) for t in passage.tokens]


def _set_progress(db: Session, assessment: Assessment, status: str, progress: str = "") -> None:
    assessment.status = status
    assessment.progress = progress or status
    db.commit()


def persist_output(db: Session, assessment: Assessment, output: ScoringOutput) -> None:
    content = get_content()
    lang = assessment.lang
    # replace word rows
    for w in list(assessment.words):
        db.delete(w)
    db.flush()
    for w in output.words:
        db.add(
            WordResult(
                assessment_id=assessment.id,
                index=w.index,
                expected=w.expected,
                heard=w.heard,
                mark=w.mark,
                start_s=w.start,
                end_s=w.end,
                score=w.score,
                source="teacher" if output.provenance.get("scored_by") == "teacher" else "model",
                detail=w.detail,
            )
        )

    if output.status != "done" or output.outcome is None:
        # There is no result row for a re-record; keep the evidence for debugging in the audit log.
        audit(
            db,
            user_id=None,
            action="assessment.needs_rerecord",
            entity="assessment",
            entity_id=assessment.id,
            detail={"reason": output.reason, "quality": output.quality},
        )
        assessment.status = AssessmentStatus.needs_rerecord.value
        assessment.progress = output.reason or "needs_rerecord"
        assessment.error = output.reason
        assessment.finished_at = datetime.now(UTC)
        if assessment.result is not None:
            db.delete(assessment.result)
        db.commit()
        return

    patterns = detect_patterns(output.words, lang, content)
    group_key, _ = group_for(output.outcome.level, content)
    activity = activity_for(output.outcome.level, lang, content)
    res = assessment.result or AssessmentResult(assessment_id=assessment.id)
    res.words_total = output.outcome.words_total
    res.words_attempted = output.outcome.words_attempted
    res.words_correct = output.outcome.words_correct
    res.wcpm = output.outcome.wcpm
    res.accuracy = output.outcome.accuracy
    res.passed = output.outcome.passed
    res.level = output.outcome.level
    res.suggestion = output.outcome.suggestion
    res.tarl_group = group_key
    res.activity_id = activity.id
    res.patterns = patterns
    res.quality = output.quality
    res.provenance = output.provenance
    res.latencies = output.latencies
    db.add(res)
    assessment.read_duration_s = output.outcome.read_duration_s
    assessment.status = AssessmentStatus.done.value
    assessment.progress = "done"
    assessment.error = None
    assessment.finished_at = datetime.now(UTC)
    db.commit()


# --------------------------------------------------------------------------------------
# Job entry point (runs in a worker thread)
# --------------------------------------------------------------------------------------


def run_assessment_job(assessment_id: int) -> None:
    db = SessionLocal()
    try:
        assessment = db.get(Assessment, assessment_id)
        if assessment is None:
            log.warning("assessment %s vanished before processing", assessment_id)
            return
        passage = assessment.passage
        content = get_content()
        registry = get_registry()

        if not assessment.audio_path or not Path(assessment.audio_path).exists():
            assessment.status = AssessmentStatus.failed.value
            assessment.error = "audio file missing"
            db.commit()
            return

        _set_progress(db, assessment, AssessmentStatus.transcribing.value, "loading")
        clip = load_wav(assessment.audio_path)
        assessment.audio_duration_s = round(clip.duration, 2)
        db.commit()

        def progress(stage: str) -> None:
            mapping = {
                "transcribing": AssessmentStatus.transcribing.value,
                "aligning": AssessmentStatus.aligning.value,
                "scoring": AssessmentStatus.scoring.value,
            }
            _set_progress(db, assessment, mapping.get(stage, stage), stage)

        if assessment.mode == "item_check":
            _suggest_letter_marks(db, assessment, clip, content, registry)
            return

        output = score_reading(
            clip,
            passage_tokens(passage),
            lang=assessment.lang,
            level=assessment.level_attempted,
            mode=assessment.mode,
            content=content,
            registry=registry,
            progress=progress,
        )
        persist_output(db, assessment, output)
        log.info(
            "assessment %s -> %s (%s) in %ss",
            assessment_id,
            assessment.status,
            output.reason or (output.outcome.level if output.outcome else "-"),
            output.latencies.get("total"),
        )
    except Exception as exc:  # keep the worker alive; surface the error to the UI
        log.exception("assessment %s failed", assessment_id)
        db.rollback()
        a = db.get(Assessment, assessment_id)
        if a is not None:
            a.status = AssessmentStatus.failed.value
            a.progress = "failed"
            a.error = str(exc)[:500]
            a.finished_at = datetime.now(UTC)
            db.commit()
    finally:
        db.close()


def _suggest_letter_marks(db: Session, assessment: Assessment, clip, content, registry) -> None:
    """Spoken letter check: store the model's suggestion per letter as ``source="model"`` word
    rows and hand the assessment back to the teacher (status stays ``draft``)."""
    from .scoring.letters import score_letters

    _set_progress(db, assessment, AssessmentStatus.aligning.value, "aligning")
    try:
        out = score_letters(
            clip, passage_tokens(assessment.passage), lang=assessment.lang, content=content, registry=registry
        )
    except Exception as exc:  # the teacher can still mark by hand
        log.exception("letter suggestions failed for %s", assessment.id)
        assessment.status = AssessmentStatus.draft.value
        assessment.progress = "suggest_failed"
        assessment.error = str(exc)[:500]
        db.commit()
        return
    for w in list(assessment.words):
        db.delete(w)
    db.flush()
    for w in out.words:
        db.add(
            WordResult(
                assessment_id=assessment.id,
                index=w.index,
                expected=w.expected,
                heard=w.heard,
                mark=w.mark,
                start_s=w.start,
                end_s=w.end,
                score=w.score,
                source="model",
                detail={**w.detail, "suggestion": True},
            )
        )
    assessment.status = AssessmentStatus.draft.value
    assessment.progress = "suggested"
    assessment.error = None
    db.commit()
    log.info("letter suggestions for %s: %s in %ss", assessment.id, out.quality.get("suggested"), out.latencies)


def finalize_item_check(db: Session, assessment: Assessment, marks: list[str]) -> None:
    content = get_content()
    ai = {
        w.index: ScoredWord(w.index, w.expected, w.heard, w.mark, w.start_s, w.end_s, w.score, dict(w.detail or {}))
        for w in assessment.words
        if w.source == "model"
    }
    output = score_item_check(
        passage_tokens(assessment.passage),
        marks,
        lang=assessment.lang,
        level=assessment.level_attempted,
        content=content,
        ai=ai or None,
        audio_duration=assessment.audio_duration_s or 0.0,
    )
    persist_output(db, assessment, output)


# --------------------------------------------------------------------------------------
# Protocol: where should this child start?
# --------------------------------------------------------------------------------------


def last_final_level(db: Session, student_id: int, lang: str) -> str | None:
    stmt = (
        select(AssessmentResult)
        .join(Assessment)
        .where(Assessment.student_id == student_id, Assessment.lang == lang)
        .where(Assessment.status == AssessmentStatus.done.value)
        .order_by(Assessment.created_at.desc())
        .limit(1)
    )
    res = db.scalars(stmt).first()
    return res.final_level if res else None


def suggest_start_level(db: Session, student: Student, lang: str) -> dict:
    content = get_content()
    proto = content.protocol
    ladder = content.levels.ladder
    previous = last_final_level(db, student.id, lang) if proto.start_from_history else None
    if previous and previous in ladder:
        level = previous if previous != "beginner" else "letter"
        reason = "history"
    else:
        level = proto.start_level_by_grade.get(student.classroom.grade, "paragraph")
        reason = "grade"
    return {"level": level, "reason": reason, "previous_level": previous}


# --------------------------------------------------------------------------------------
# Retention
# --------------------------------------------------------------------------------------


def audio_expiry(research_consent: bool) -> datetime | None:
    if research_consent:
        return None
    return datetime.now(UTC) + timedelta(days=get_settings().audio_retention_days)


def sweep_expired_audio(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    stmt = select(Assessment).where(
        Assessment.audio_path.is_not(None),
        Assessment.audio_expires_at.is_not(None),
        Assessment.audio_expires_at < now,
    )
    removed = 0
    for a in db.scalars(stmt):
        p = Path(a.audio_path or "")
        try:
            if p.exists():
                p.unlink()
            removed += 1
        except OSError as exc:  # pragma: no cover
            log.warning("could not delete %s: %s", p, exc)
        a.audio_path = None
    db.commit()
    return removed
