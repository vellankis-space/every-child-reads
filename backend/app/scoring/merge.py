"""Combine ASR tracking with acoustic evidence into one mark per reference word.

Decision table (thresholds in ``content/levels.yaml -> scoring``):

| ASR heard        | similarity            | expected word fits the audio (GOP)   | mark          |
|------------------|-----------------------|--------------------------------------|---------------|
| this word        | >= sim_read_min       | not vetoed                           | read          |
| this word        | >= sim_read_min       | <= gop_veto_max (ASR auto-corrected) | mispronounced |
| this word        | mispronounced band    | strong                               | read          |
| this word        | mispronounced band    | otherwise                            | mispronounced |
| another word     | < sim_mispronounced   | strong                               | uncertain     |
| another word     | < sim_mispronounced   | otherwise                            | substituted   |
| nothing          | -                     | no speech where it should be         | skipped       |
| nothing          | -                     | speech there, expected word fits     | read          |
| nothing          | -                     | speech there, but not this word      | uncertain     |

"Strong" = GOP >= gop_read_min **and** the expected word explains the span at least
``gop_ratio_read`` (near-miss band) or ``gop_ratio`` (substitution band) x as well as what
the ASR heard. Words past the reading's end are
``not_reached``; in the tail-tolerance zone without ASR evidence they are never claimed as
read or skipped. Without ASR the aligner alone never claims ``skipped``.

Self-corrections, repetitions, insertions and hesitations are recorded in ``detail.events``;
following EGRA/ASER conventions they are not errors (the final attempt is what is scored).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..content.loader import ScoringThresholds
from ..models import WordMark
from .prefix import PrefixAlignment
from .verify import Evidence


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


def _trailing_unread(ev: list[Evidence], weak_max: float, min_run: int = 3) -> int:
    """Index from which a trailing run of weak alignments starts (aligner-only tail detection)."""
    k = len(ev)
    while k > 0:
        g = ev[k - 1].gop
        if g is not None and g > weak_max:
            break
        k -= 1
    return k if len(ev) - k >= min_run else len(ev)


def _strong(e: Evidence, th: ScoringThresholds, ratio: float) -> bool:
    """The expected word fits its span well, and at least ``ratio`` x as well as what was heard."""
    if e.gop is None or e.gop < th.gop_read_min:
        return False
    return e.gop_hyp is None or e.gop >= ratio * e.gop_hyp


def merge_marks(
    surfaces: list[str],
    evidence: list[Evidence],
    prefix: PrefixAlignment | None,
    th: ScoringThresholds,
    *,
    asr_available: bool,
    aligned: bool = True,
) -> list[ScoredWord]:
    """``aligned`` is False when the acoustic pass failed: then no GOP exists and words the
    ASR did not hear are ``uncertain`` (we cannot tell), never ``skipped``."""
    n = len(surfaces)
    last_matched: int | None = None
    if prefix is not None and asr_available:
        last = prefix.last_reached if prefix.last_matched is not None else -1
        last_matched = prefix.last_matched
    else:
        last = _trailing_unread(evidence, th.gop_weak_max) - 1

    out: list[ScoredWord] = []
    for i in range(n):
        e = evidence[i]
        hm = prefix.match_for(i) if (prefix is not None and asr_available) else None
        g = e.gop
        detail: dict = {"gop": None if g is None else round(g, 3)}
        if e.gop_hyp is not None:
            detail["gop_hyp"] = round(e.gop_hyp, 3)
        if e.timing:
            detail["timing"] = e.timing
        heard: str | None = None
        start, end = e.start, e.end

        if i > last:
            mark = WordMark.not_reached
            start = end = None
        elif hm is not None:
            detail.update({"sim": round(hm.sim, 4), "hyp": hm.text})
            if hm.sim >= th.sim_read_min:
                if aligned and g is not None and g <= th.gop_veto_max:
                    # The recogniser wrote the expected word but the audio doesn't support it:
                    # language-model "auto-correction" of a misreading.
                    mark, heard = WordMark.mispronounced, hm.text
                    detail["veto"] = True
                else:
                    mark = WordMark.read
            elif hm.sim >= th.sim_mispronounced_min:
                ok = _strong(e, th, th.gop_ratio_read)
                mark, heard = (WordMark.read, None) if ok else (WordMark.mispronounced, hm.text)
            else:
                ok = _strong(e, th, th.gop_ratio)
                mark, heard = (WordMark.uncertain, hm.text) if ok else (WordMark.substituted, hm.text)
        elif last_matched is not None and i > last_matched:
            # Tail-tolerance zone with no ASR evidence: never claim read/skipped here.
            mark = WordMark.uncertain if (g is not None and g >= th.gop_read_min) else WordMark.not_reached
            if mark == WordMark.not_reached:
                start = end = None
        elif asr_available:
            if not aligned:
                mark = WordMark.uncertain
            elif e.no_audio:
                mark = WordMark.skipped  # no speech where the word should be
            elif g is not None and g >= th.gop_read_min:
                mark = WordMark.read  # the recogniser dropped it, the audio has it
            elif e.start is None:
                mark = WordMark.skipped  # no room for it between its neighbours
            else:
                # Speech is there but it isn't this word, and the recogniser heard nothing we
                # can name: don't accuse - let the teacher listen.
                mark = WordMark.uncertain
            if e.no_audio:
                detail["no_audio"] = True
        else:  # aligner only: never claim "skipped" without ASR evidence
            mark = WordMark.read if (g is not None and g >= th.gop_read_min) else WordMark.uncertain

        if e.events and mark != WordMark.not_reached:
            detail["events"] = list(e.events)
        out.append(
            ScoredWord(i, surfaces[i], heard, mark.value, start, end, None if g is None else round(g, 4), detail)
        )
    return out
