"""Personalised practice sheet content (language-neutral data; rendered by pdf.py / frontend)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date

from ..content.loader import ContentStore
from ..models import WordMark
from .tarl import activity_for, activity_json, group_for

ERROR_MARKS = {WordMark.substituted.value, WordMark.mispronounced.value, WordMark.skipped.value}


@dataclass
class SheetData:
    lang: str
    title: dict
    child_name: dict
    class_label: str
    school_name: dict
    date: str
    level: str
    level_label: dict
    level_color: str
    group_label: dict
    activity: dict
    stats: dict
    error_words: list[dict]
    drills: list[dict]
    reread: str
    reread_title: str
    sections: dict
    parent_note: dict
    patterns: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return asdict(self)


def _reread_excerpt(text: str, max_words: int = 60) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    cut = " ".join(words[:max_words])
    for stop in (".", "!", "?", "\u0964"):
        k = cut.rfind(stop)
        if k > len(cut) // 2:
            return cut[: k + 1]
    return cut + " …"


def build_sheet(
    *,
    lang: str,
    content: ContentStore,
    child_name: dict,
    class_label: str,
    school_name: dict,
    final_level: str,
    passage_title: str,
    passage_text: str,
    words: list[dict],
    patterns: list[dict],
    stats: dict,
    when: date | None = None,
) -> SheetData:
    sheet_cfg = content.tarl.sheet
    level_def = content.levels.levels[final_level]
    group_key, group = group_for(final_level, content)
    activity = activity_for(final_level, lang, content)

    error_words = [
        {"expected": w["expected"], "heard": w.get("heard"), "mark": w["mark"]}
        for w in words
        if w["mark"] in ERROR_MARKS
    ][: sheet_cfg.max_error_words]

    drills: list[dict] = []
    bank = content.tarl.drills.get(lang, {})
    for p in patterns:
        items = bank.get(p.get("drill_key", ""), [])[: sheet_cfg.max_drill_items]
        if items:
            drills.append({"pattern_id": p["id"], "label": p["label"], "tip": p["tip"], "items": items})
    if not drills:  # always give the family something to practise
        default_key = {"te": "gunintalu", "en": "sight_words"}[lang]
        items = bank.get(default_key, [])[: sheet_cfg.max_drill_items]
        if items:
            drills.append(
                {
                    "pattern_id": default_key,
                    "label": {"te": "రోజువారీ అభ్యాసం", "en": "Daily practice"},
                    "tip": {"te": "", "en": ""},
                    "items": items,
                }
            )

    return SheetData(
        lang=lang,
        title=sheet_cfg.title.model_dump(),
        child_name=child_name,
        class_label=class_label,
        school_name=school_name,
        date=(when or date.today()).isoformat(),
        level=final_level,
        level_label=level_def.label.model_dump(),
        level_color=level_def.color,
        group_label=group.label.model_dump(),
        activity=activity_json(activity),
        stats=stats,
        error_words=error_words,
        drills=drills,
        reread=_reread_excerpt(passage_text),
        reread_title=passage_title,
        sections={k: v.model_dump() for k, v in sheet_cfg.sections.items()},
        parent_note=sheet_cfg.parent_note.model_dump(),
        patterns=patterns,
    )
