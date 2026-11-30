"""End-to-end scoring for one recording (or one set of teacher item marks).

Order of operations for ``oral_reading`` / ``word_list``:
  1. quality pre-checks (duration, RMS)
  2. ASR (optional) -> hypothesis with word timings
  3. prefix detection: how far into the reference did the child get?
  4. forced alignment of the reference *prefix* (star tokens absorb repetitions)
  5. merge -> word marks -> WCPM / accuracy -> pass/fail -> level + suggestion
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..content.loader import ContentStore
from ..models import WordMark
from ..speech.audio import AudioClip
from ..speech.base import AlignmentError, WordSpan
from ..speech.registry import SpeechRegistry, inference_lock
from ..text.tokenize import Token
from .merge import ScoredWord, merge_marks
from .metrics import ATTEMPTED, Outcome, compute_outcome
from .prefix import PrefixAlignment, align_hypothesis

log = logging.getLogger(__name__)

ProgressCb = Callable[[str], None]


@dataclass
class ScoringOutput:
    status: str  # done | needs_rerecord
    words: list[ScoredWord]
    outcome: Outcome | None
    quality: dict = field(default_factory=dict)
    latencies: dict = field(default_factory=dict)
    transcript: str = ""
    provenance: dict = field(default_factory=dict)
    reason: str | None = None


class _Timer:
    def __init__(self) -> None:
        self.marks: dict[str, float] = {}
        self._t0 = time.perf_counter()

    def lap(self, name: str) -> None:
        now = time.perf_counter()
        self.marks[name] = round(now - self._t0, 3)
        self._t0 = now

    def total(self) -> dict:
        d = dict(self.marks)
        d["total"] = round(sum(self.marks.values()), 3)
        return d


def voiced_ratio(clip: AudioClip, frame_s: float = 0.025, level: float = 0.02) -> float:
    """Share of 25 ms frames whose RMS clears a speech-like level."""
    n = max(1, int(clip.sr * frame_s))
    k = len(clip.samples) // n
    if k == 0:
        return 0.0
    frames = clip.samples[: k * n].reshape(k, n)
    rms = np.sqrt((frames.astype(np.float64) ** 2).mean(axis=1))
    return round(float((rms > level).mean()), 3)


def _unrecognised_reason(text: str, voiced: float) -> str:
    """Explain *why* nothing matched, so the teacher knows what to change on the re-record."""
    if voiced < 0.1:
        return "silence"
    toks = text.lower().replace("-", " ").split()
    if len(toks) >= 10 and max(toks.count(t) for t in set(toks)) / len(toks) > 0.5:
        return "unclear_audio"  # recogniser looped on noise, humming or babble
    return "nothing_recognised"


def _rerecord(reason: str, words: list[ScoredWord], quality: dict, timer: _Timer, prov: dict) -> ScoringOutput:
    return ScoringOutput("needs_rerecord", words, None, quality, timer.total(), "", prov, reason)


def score_reading(
    clip: AudioClip,
    tokens: list[Token],
    *,
    lang: str,
    level: str,
    mode: str,
    content: ContentStore,
    registry: SpeechRegistry,
    progress: ProgressCb | None = None,
) -> ScoringOutput:
    th = content.levels.scoring
    timer = _Timer()
    surfaces = [t.surface for t in tokens]
    norms = [t.norm for t in tokens]
    n = len(norms)
    provenance = {"rules_version": content.rules_version, "mode": mode, **registry.provenance(lang)}
    quality: dict = {"rms": round(clip.rms(), 5), "audio_seconds": round(clip.duration, 2)}

    if clip.duration < th.quality.min_read_seconds:
        return _rerecord("too_short", [], quality, timer, provenance)
    if quality["rms"] < th.quality.min_rms:
        return _rerecord("silence", [], quality, timer, provenance)
    timer.lap("precheck")

    # ---- 1. ASR -------------------------------------------------------------------------
    transcript_text = ""
    prefix: PrefixAlignment | None = None
    asr_available = False
    transcriber = registry.transcriber(lang)
    if transcriber is not None:
        if progress:
            progress("transcribing")
        try:
            with inference_lock:
                transcript = transcriber.transcribe(clip.samples, clip.sr, lang)
            transcript_text = transcript.text
            prefix = align_hypothesis(
                norms,
                transcript.words,
                lang,
                variants=content.variants,
                match_threshold=th.sim_mispronounced_min,
                tail_tolerance=th.prefix_tail_tolerance,
            )
            asr_available = True
            quality["hyp_words"] = len(transcript.words)
            quality["hyp_matched"] = len(prefix.pairs)
        except Exception as exc:  # degrade to aligner-only
            log.exception("ASR failed, continuing aligner-only: %s", exc)
            quality["asr_error"] = str(exc)[:200]
            provenance["asr_degraded"] = True
    timer.lap("asr")

    if asr_available and prefix is not None and prefix.last_matched is None:
        quality["hyp_excerpt"] = transcript_text[:200]
        quality["voiced_ratio"] = voiced_ratio(clip)
        return _rerecord(_unrecognised_reason(transcript_text, quality["voiced_ratio"]), [], quality, timer, provenance)

    # ---- 2. Forced alignment of the reached prefix --------------------------------------
    if progress:
        progress("aligning")
    last = prefix.last_reached if (asr_available and prefix is not None) else n - 1
    spans: list[WordSpan | None] = [None] * n
    align_error: str | None = None
    try:
        with inference_lock:
            aligned = registry.aligner().align(clip.samples, clip.sr, norms[: last + 1], lang)
        for s in aligned:
            if 0 <= s.index < n:
                spans[s.index] = s
    except AlignmentError as exc:
        align_error = str(exc)
        quality["align_error"] = align_error
        if not asr_available:
            return _rerecord("alignment_failed", [], quality, timer, provenance)
    timer.lap("align")

    # ---- 3. Merge + metrics -------------------------------------------------------------
    if progress:
        progress("scoring")
    words = merge_marks(surfaces, norms, spans, prefix, th, asr_available=asr_available)
    attempted_scores = [w.score for w in words if w.mark in ATTEMPTED and w.score is not None]
    mean_align = round(sum(attempted_scores) / len(attempted_scores), 3) if attempted_scores else 0.0
    quality["mean_align"] = mean_align
    quality["attempted"] = sum(1 for w in words if w.mark in ATTEMPTED)
    quality["uncertain"] = sum(1 for w in words if w.mark == WordMark.uncertain.value)

    if align_error is None and mean_align < th.quality.min_mean_align_score and quality["attempted"] > 0:
        # Alignment found almost nothing where the child supposedly read: do not trust the marks.
        hyp_ok = asr_available and quality.get("hyp_matched", 0) >= max(3, quality["attempted"] // 3)
        if not hyp_ok:
            return _rerecord("low_confidence", words, quality, timer, provenance)

    outcome = compute_outcome(
        words,
        lang=lang,
        level_attempted=level,
        mode=mode,
        audio_duration=clip.duration,
        content=content,
    )
    quality["coverage"] = outcome.coverage
    timer.lap("score")
    return ScoringOutput("done", words, outcome, quality, timer.total(), transcript_text, provenance)


def score_item_check(
    tokens: list[Token],
    marks: list[str],
    *,
    lang: str,
    level: str,
    content: ContentStore,
) -> ScoringOutput:
    """Teacher-marked letter check. ``marks[i]`` in {"correct", "incorrect", "skipped"}."""
    words: list[ScoredWord] = []
    for t in tokens:
        m = marks[t.index] if t.index < len(marks) else "skipped"
        mark = {
            "correct": WordMark.read,
            "incorrect": WordMark.mispronounced,
            "skipped": WordMark.not_reached,
        }.get(m, WordMark.not_reached)
        words.append(ScoredWord(t.index, t.surface, None, mark.value, None, None, None, {"teacher": m}))
    outcome = compute_outcome(
        words, lang=lang, level_attempted=level, mode="item_check", audio_duration=0.0, content=content
    )
    prov = {"rules_version": content.rules_version, "mode": "item_check", "scored_by": "teacher"}
    return ScoringOutput("done", words, outcome, {"teacher_marked": True}, {"total": 0.0}, "", prov)
