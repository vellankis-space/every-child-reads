"""ORM -> JSON serializers shared by routers."""

from __future__ import annotations

from datetime import UTC, datetime

from .content import get_content
from .models import (
    Assessment,
    AssessmentResult,
    Classroom,
    Passage,
    School,
    Student,
    User,
    WordResult,
    as_utc,
)
from .recommend.tarl import activity_for, activity_json, group_for


def name_of(obj) -> dict:
    return {"te": getattr(obj, "name_te", ""), "en": getattr(obj, "name_en", "")}


def classroom_label(c: Classroom) -> str:
    return f"Class {c.grade}-{c.section}"


def user_json(u: User) -> dict:
    return {
        "id": u.id,
        "name": name_of(u),
        "role": u.role,
        "title": {"te": u.title_te, "en": u.title_en},
        "scope": {"type": u.scope_type, "id": u.scope_id},
    }


def school_json(s: School) -> dict:
    return {"id": s.id, "name": name_of(s), "udise_code": s.udise_code, "mandal_id": s.mandal_id}


def classroom_json(c: Classroom, student_count: int | None = None) -> dict:
    d = {
        "id": c.id,
        "grade": c.grade,
        "section": c.section,
        "label": classroom_label(c),
        "school_id": c.school_id,
        "school": school_json(c.school) if c.school else None,
    }
    if student_count is not None:
        d["student_count"] = student_count
    return d


def student_json(s: Student, latest: dict | None = None) -> dict:
    return {
        "id": s.id,
        "name": name_of(s),
        "gender": s.gender,
        "roll_no": s.roll_no,
        "udise_id": s.udise_id,
        "classroom_id": s.classroom_id,
        "classroom": classroom_json(s.classroom) if s.classroom else None,
        "latest": latest or {},
    }


def passage_json(p: Passage, include_tokens: bool = False) -> dict:
    d = {
        "id": p.id,
        "slug": p.slug,
        "lang": p.lang,
        "level": p.level,
        "difficulty": p.difficulty,
        "mode": p.mode,
        "title": p.title,
        "text": p.text,
        "items": p.items,
        "word_count": len(p.tokens),
        "sentences": p.sentences,
        "metrics": p.metrics,
        "status": p.status,
        "source": p.source,
        "topic": p.topic,
        "grade_hint": p.grade_hint,
        "rules_version": p.rules_version,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }
    if include_tokens:
        d["tokens"] = p.tokens
    return d


def word_json(w: WordResult) -> dict:
    return {
        "index": w.index,
        "expected": w.expected,
        "heard": w.heard,
        "mark": w.mark,
        "start": w.start_s,
        "end": w.end_s,
        "score": w.score,
        "source": w.source,
        "detail": w.detail,
    }


def result_json(r: AssessmentResult, lang: str, previous_level: str | None = None) -> dict:
    content = get_content()
    levels = content.levels
    final = r.final_level
    level_def = levels.levels[final]
    group_key, group = group_for(final, content)
    activity = activity_for(final, lang, content)
    improved = None
    if previous_level in levels.levels:
        improved = levels.order(final) > levels.order(previous_level)
    return {
        "words_total": r.words_total,
        "words_attempted": r.words_attempted,
        "words_correct": r.words_correct,
        "wcpm": r.wcpm,
        "accuracy": r.accuracy,
        "passed": r.passed,
        "level": r.level,
        "final_level": final,
        "level_label": level_def.label.model_dump(),
        "level_color": level_def.color,
        "suggestion": r.suggestion,
        "teacher_override_level": r.teacher_override_level,
        "override_reason": r.override_reason,
        "tarl_group": group_key,
        "group_label": group.label.model_dump(),
        "activity": activity_json(activity),
        "patterns": r.patterns,
        "quality": r.quality,
        "provenance": r.provenance,
        "latencies": r.latencies,
        "previous_level": previous_level,
        "improved": improved,
    }


def assessment_json(
    a: Assessment,
    *,
    include_words: bool = True,
    previous_level: str | None = None,
    next_passage_id: int | None = None,
) -> dict:
    now = datetime.now(UTC)
    audio_available = bool(a.audio_path) and (a.audio_expires_at is None or as_utc(a.audio_expires_at) > now)
    d = {
        "id": a.id,
        "student": student_json(a.student) if a.student else None,
        "passage": passage_json(a.passage, include_tokens=True) if a.passage else None,
        "cycle_id": a.cycle_id,
        "lang": a.lang,
        "level_attempted": a.level_attempted,
        "mode": a.mode,
        "consent": a.consent,
        "research_consent": a.research_consent,
        "status": a.status,
        "progress": a.progress,
        "error": a.error,
        "audio_available": audio_available,
        "audio_duration_s": a.audio_duration_s,
        "audio_expires_at": a.audio_expires_at.isoformat() if a.audio_expires_at else None,
        "read_duration_s": a.read_duration_s,
        "parent_assessment_id": a.parent_assessment_id,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "finished_at": a.finished_at.isoformat() if a.finished_at else None,
        "result": result_json(a.result, a.lang, previous_level) if a.result else None,
        "next_passage_id": next_passage_id,
    }
    if include_words:
        d["words"] = [word_json(w) for w in a.words]
    return d
