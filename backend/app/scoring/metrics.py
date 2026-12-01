"""WCPM, accuracy, pass/fail and level outcome."""

from __future__ import annotations

from dataclasses import dataclass

from ..content.loader import ContentStore
from ..models import WordMark
from .merge import ScoredWord

ATTEMPTED = {
    WordMark.read.value,
    WordMark.substituted.value,
    WordMark.mispronounced.value,
    WordMark.skipped.value,
}


@dataclass
class Outcome:
    words_total: int
    words_attempted: int
    words_correct: int
    words_uncertain: int
    read_duration_s: float
    wcpm: float | None
    accuracy: float | None
    passed: bool
    level: str
    suggestion: str | None
    coverage: float | None = None
    clpm: float | None = None  # correct letters per minute (letter checks with a recording)


def read_duration(words: list[ScoredWord], fallback: float, min_seconds: float = 1.0) -> float:
    starts = [w.start for w in words if w.mark != WordMark.not_reached.value and w.start is not None]
    ends = [w.end for w in words if w.mark != WordMark.not_reached.value and w.end is not None]
    if starts and ends and max(ends) > min(starts):
        return max(min_seconds, round(max(ends) - min(starts), 2))
    return max(min_seconds, round(fallback, 2))


def compute_outcome(
    words: list[ScoredWord],
    *,
    lang: str,
    level_attempted: str,
    mode: str,
    audio_duration: float,
    content: ContentStore,
) -> Outcome:
    attempted = [w for w in words if w.mark in ATTEMPTED]
    correct = [w for w in words if w.mark == WordMark.read.value]
    uncertain = [w for w in words if w.mark == WordMark.uncertain.value]
    duration = read_duration(words, audio_duration, content.levels.scoring.quality.min_read_seconds)

    accuracy = round(len(correct) / len(attempted), 3) if attempted else 0.0
    wcpm = round(len(correct) / (duration / 60.0), 1) if mode == "oral_reading" else None
    clpm = None
    if mode == "item_check" and audio_duration > 0:
        clpm = round(len(correct) / (duration / 60.0), 1)

    crit = content.levels.criteria(lang, level_attempted)
    passed = bool(attempted) and accuracy >= (crit.accuracy_min if crit else 0.8)
    if passed and crit and crit.wcpm_min is not None and wcpm is not None:
        passed = wcpm >= crit.wcpm_min

    # A child who stops early has not shown they can read this level, however fluent the
    # part they read was. Exempt readings cut off by the protocol's time limit. Applies to
    # letter checks too: answering 2 of 10 letters correctly is not 100%.
    coverage: float | None = None
    if words:
        reached = sum(1 for w in words if w.mark != WordMark.not_reached.value)
        coverage = round(reached / len(words), 3)
        rec = content.protocol.recording
        time_limit = rec.item_check_max_seconds if mode == "item_check" else rec.max_seconds
        timed_out = audio_duration > 0 and audio_duration >= time_limit - 1.0
        if passed and not timed_out and coverage < content.levels.scoring.min_coverage:
            passed = False

    ladder = content.levels
    proto = content.protocol
    if passed:
        level = level_attempted
        suggestion = "up" if ladder.next_up(level) and level != proto.on_pass.max_level else None
    else:
        down = ladder.next_down(level_attempted)
        if level_attempted == proto.on_fail.min_level or down is None:
            level = proto.fail_at_min_level
            suggestion = None
        else:
            level = down
            suggestion = "down"
    return Outcome(
        len(words),
        len(attempted),
        len(correct),
        len(uncertain),
        duration,
        wcpm,
        accuracy,
        passed,
        level,
        suggestion,
        coverage,
        clpm,
    )
