"""TaRL grouping: the group *is* the reading level; the activity depends on group + language."""

from __future__ import annotations

from ..content.loader import ActivityDef, ContentStore, GroupDef


def group_for(level: str, content: ContentStore) -> tuple[str, GroupDef]:
    groups = content.tarl.groups
    if level in groups:
        return level, groups[level]
    # Fall back to the nearest lower level that has a group definition.
    ladder = content.levels.ladder
    for lvl in reversed(ladder[: ladder.index(level) + 1]):
        if lvl in groups:
            return lvl, groups[lvl]
    first = ladder[0]
    return first, groups[first]


def activity_for(level: str, lang: str, content: ContentStore) -> ActivityDef:
    _, group = group_for(level, content)
    return group.activities.get(lang) or next(iter(group.activities.values()))


def activity_json(activity: ActivityDef) -> dict:
    return {
        "id": activity.id,
        "title": activity.title.model_dump(),
        "minutes": activity.minutes,
        "steps": activity.steps,
    }
