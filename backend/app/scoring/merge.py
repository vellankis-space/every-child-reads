"""Merge alignment confidence with ASR evidence into per-word marks."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..content.loader import ScoringThresholds
from ..models import WordMark
from ..speech.base import WordSpan
from .prefix import PrefixAlignment


@dataclass
class ScoredWord:
    index: int
    expected: str
    heard: str | None
    mark: str
    start: float | None
    end: float | None
    score: float | None
    detail: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {
            "index": self.index,
            "expected": self.expected,
            "heard": self.heard,
            "mark": self.mark,
            "start": self.start,
            "end": self.end,
            "score": self.score,
            "detail": self.detail,
        }


def _trailing_unread(spans: list[WordSpan | None], weak_max: float, min_run: int = 3) -> int:
    """Index from which a trailing run of weak alignments starts (aligner-only tail detection)."""
    k = len(spans)
    while k > 0:
        s = spans[k - 1]
        if s is not None and s.score > weak_max:
            break
        k -= 1
    return k if len(spans) - k >= min_run else len(spans)


def merge_marks(
    surfaces: list[str],
    norms: list[str],
    spans: list[WordSpan | None],
    prefix: PrefixAlignment | None,
    th: ScoringThresholds,
    *,
    asr_available: bool,
) -> list[ScoredWord]:
    n = len(norms)
    last_matched: int | None = None
    if prefix is not None and asr_available:
        last = prefix.last_reached
        last_matched = prefix.last_matched
        if prefix.last_matched is None:
            last = -1
    else:
        last = _trailing_unread(spans, th.align_weak_max) - 1

    out: list[ScoredWord] = []
    for i in range(n):
        span = spans[i] if i < len(spans) else None
        a = span.score if span is not None else 0.0
        hm = prefix.match_for(i) if (prefix is not None and asr_available) else None
        start = span.start if span is not None else (hm.start if hm else None)
        end = span.end if span is not None else (hm.end if hm else None)
        detail: dict = {"align": round(a, 3)}
        heard: str | None = None

        if i > last:
            mark = WordMark.not_reached
        elif hm is not None:
            detail.update({"sim": hm.sim, "hyp": hm.text})
            if hm.sim >= th.sim_read_min:
                mark = WordMark.read
            elif hm.sim >= th.sim_mispronounced_min:
                mark, heard = WordMark.mispronounced, hm.text
            elif a >= th.align_override_min:
                # The recogniser heard another word but the aligner is very sure: don't accuse.
                mark, heard = WordMark.uncertain, hm.text
            else:
                mark, heard = WordMark.substituted, hm.text
        elif last_matched is not None and i > last_matched:
            # Tail tolerance zone after the last recognised word with no ASR evidence: the
            # aligner always finds *something*, so never claim read/skipped here.
            mark = WordMark.uncertain if a >= th.align_override_min else WordMark.not_reached
        elif asr_available:
            if a >= th.align_read_min:
                mark = WordMark.read
            elif a <= th.align_weak_max:
                mark = WordMark.skipped
            else:
                mark = WordMark.uncertain
        else:  # aligner only: never claim "skipped" without ASR evidence
            mark = WordMark.read if a >= th.align_read_min else WordMark.uncertain

        out.append(
            ScoredWord(
                i,
                surfaces[i],
                heard,
                mark.value,
                start,
                end,
                round(a, 4) if span is not None else None,
                detail,
            )
        )
    return out
