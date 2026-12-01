"""Passage library: list, validate, add/edit (frozen tokenisation on save) + content metadata."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select

from ..audit import audit
from ..content import get_content
from ..content.loader import DIFFICULTIES
from ..content.passages import freeze_passage
from ..deps import DbDep, UserDep, require_roles
from ..models import Assessment, Passage, PassageStatus
from ..schemas import PassageIn, PassageValidateIn
from ..serializers import passage_json

router = APIRouter(tags=["passages"])

EDITOR_ROLES = ("admin", "hm", "meo", "deo", "teacher")


def _slugify(title: str, lang: str, db) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "passage"
    base = f"{lang}-{base}"[:60]
    slug = base
    n = 2
    while db.scalar(select(func.count(Passage.id)).where(Passage.slug == slug)):
        slug = f"{base}-{n}"
        n += 1
    return slug


@router.get("/content/meta")
def content_meta(_: UserDep) -> dict:
    c = get_content()
    return {
        "rules_version": c.rules_version,
        "ladder": c.levels.ladder,
        "levels": {
            k: {
                "order": v.order,
                "mode": v.mode,
                "color": v.color,
                "label": v.label.model_dump(),
                "label_en_ladder": v.label_en_ladder,
                "description": v.description.model_dump(),
            }
            for k, v in c.levels.levels.items()
        },
        "pass_criteria": {
            lang: {lvl: crit.model_dump() for lvl, crit in d.items()} for lang, d in c.levels.pass_criteria.items()
        },
        "grade_expectations": c.levels.grade_expectations,
        "difficulties": {
            k: {"order": d.order, "label": d.label.model_dump()}
            for k, d in sorted(c.levels.difficulties.items(), key=lambda kv: kv[1].order)
        },
        "protocol": c.protocol.model_dump(),
        "groups": {k: g.label.model_dump() for k, g in c.tarl.groups.items()},
        "patterns": {
            lang: [{"id": p.id, "label": p.label.model_dump(), "tip": p.tip.model_dump()} for p in cfg.patterns]
            for lang, cfg in c.patterns.items()
        },
        "validation": c.validation_rules,
        "marks": ["read", "substituted", "mispronounced", "skipped", "not_reached", "uncertain"],
    }


@router.get("/passages")
def list_passages(
    db: DbDep,
    _: UserDep,
    lang: str | None = Query(default=None),
    level: str | None = Query(default=None),
    difficulty: str | None = Query(default=None, pattern="^(low|medium|high)$"),
    mode: str | None = Query(default=None),
    status_: str | None = Query(default=None, alias="status"),
    include_archived: bool = False,
) -> list[dict]:
    rank = {d: i for i, d in enumerate(DIFFICULTIES)}
    difficulty_order = case(rank, value=Passage.difficulty, else_=len(rank))
    stmt = select(Passage).order_by(Passage.lang, Passage.level, difficulty_order, Passage.id)
    if lang:
        stmt = stmt.where(Passage.lang == lang)
    if level:
        stmt = stmt.where(Passage.level == level)
    if difficulty:
        stmt = stmt.where(Passage.difficulty == difficulty)
    if mode:
        stmt = stmt.where(Passage.mode == mode)
    if status_:
        stmt = stmt.where(Passage.status == status_)
    elif not include_archived:
        stmt = stmt.where(Passage.status != PassageStatus.archived.value)
    return [passage_json(p) for p in db.scalars(stmt)]


@router.get("/passages/{passage_id}")
def get_passage(passage_id: int, db: DbDep, _: UserDep) -> dict:
    p = db.get(Passage, passage_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "passage not found")
    return passage_json(p, include_tokens=True)


@router.post("/passages/validate")
def validate(body: PassageValidateIn, _: UserDep) -> dict:
    content = get_content()
    if body.level not in content.levels.levels:
        raise HTTPException(422, "unknown level")
    frozen = freeze_passage(content, lang=body.lang, level=body.level, mode=body.mode, text=body.text, items=body.items)
    v = frozen.validation
    return {
        "ok": v.ok,
        "metrics": v.metrics,
        "violations": v.violations,
        "warnings": v.warnings,
        "tokens": [t.surface for t in frozen.tokens],
    }


@router.post("/passages", dependencies=[Depends(require_roles(*EDITOR_ROLES))])
def create_passage(body: PassageIn, db: DbDep, user: UserDep) -> dict:
    content = get_content()
    if body.level not in content.levels.levels or body.level == "beginner":
        raise HTTPException(422, "unknown level")
    expected_mode = content.levels.mode_for(body.level)
    if expected_mode and body.mode != expected_mode:
        raise HTTPException(422, f"level {body.level} uses mode {expected_mode}")
    frozen = freeze_passage(content, lang=body.lang, level=body.level, mode=body.mode, text=body.text, items=body.items)
    if not frozen.validation.ok and not body.force:
        raise HTTPException(
            422,
            {"violations": frozen.validation.violations, "metrics": frozen.validation.metrics},
        )
    p = Passage(
        slug=_slugify(body.title, body.lang, db),
        lang=body.lang,
        level=body.level,
        mode=body.mode,
        title=body.title.strip(),
        text=frozen.text,
        tokens=frozen.tokens_json,
        items=frozen.items,
        sentences=frozen.sentences,
        metrics={
            **frozen.validation.metrics,
            "validation_ok": frozen.validation.ok,
            "violations": frozen.validation.violations,
        },
        status=body.status if body.status in {s.value for s in PassageStatus} else PassageStatus.custom.value,
        source=f"added by {user.name_en}",
        topic=body.topic,
        grade_hint=body.grade_hint,
        difficulty=body.difficulty,
        rules_version=content.rules_version,
        created_by=user.id,
    )
    db.add(p)
    db.flush()
    audit(db, user_id=user.id, action="passage.create", entity="passage", entity_id=p.id, detail={"slug": p.slug})
    db.commit()
    return passage_json(p, include_tokens=True)


@router.put("/passages/{passage_id}", dependencies=[Depends(require_roles(*EDITOR_ROLES))])
def update_passage(passage_id: int, body: PassageIn, db: DbDep, user: UserDep) -> dict:
    p = db.get(Passage, passage_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "passage not found")
    content = get_content()
    used = db.scalar(select(func.count(Assessment.id)).where(Assessment.passage_id == passage_id)) or 0
    frozen = freeze_passage(content, lang=body.lang, level=body.level, mode=body.mode, text=body.text, items=body.items)
    text_changed = frozen.text != p.text or frozen.items != p.items
    if text_changed and used:
        # Earlier results are word-indexed against this text; never rewrite it (force only
        # overrides the level-fit validator).
        raise HTTPException(status.HTTP_409_CONFLICT, {"reason": "passage_in_use", "assessments": used})
    if not frozen.validation.ok and not body.force:
        raise HTTPException(
            422,
            {"violations": frozen.validation.violations, "metrics": frozen.validation.metrics},
        )
    p.lang, p.level, p.mode = body.lang, body.level, body.mode
    p.title = body.title.strip()
    p.topic, p.grade_hint, p.difficulty = body.topic, body.grade_hint, body.difficulty
    if body.status in {s.value for s in PassageStatus}:
        p.status = body.status
    if text_changed:
        p.text, p.tokens, p.items, p.sentences = frozen.text, frozen.tokens_json, frozen.items, frozen.sentences
        p.rules_version = content.rules_version
    p.metrics = {
        **frozen.validation.metrics,
        "validation_ok": frozen.validation.ok,
        "violations": frozen.validation.violations,
    }
    audit(
        db,
        user_id=user.id,
        action="passage.update",
        entity="passage",
        entity_id=p.id,
        detail={"text_changed": text_changed},
    )
    db.commit()
    return passage_json(p, include_tokens=True)


@router.post("/passages/{passage_id}/archive", dependencies=[Depends(require_roles("admin"))])
def archive_passage(passage_id: int, db: DbDep, user: UserDep) -> dict:
    p = db.get(Passage, passage_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "passage not found")
    p.status = PassageStatus.archived.value
    audit(db, user_id=user.id, action="passage.archive", entity="passage", entity_id=p.id)
    db.commit()
    return passage_json(p)
