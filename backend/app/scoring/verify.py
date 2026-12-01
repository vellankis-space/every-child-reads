"""Second pass: acoustic evidence for every reference word.

Given the ASR tracking (``prefix.py``) and one CTC analysis of the recording
(``Emissions``), collect per reference word:

* **timing** - from the words the child actually said. The ASR transcript is force-aligned to
  the audio, so a word's clip is the audio of that word. Unsaid reference words are never
  squeezed into the recording (that was what shifted clips onto the previous word).
* **goodness of pronunciation** of the expected word in that span, and of what the ASR heard,
  so the decision can ask "does the expected word explain this audio as well as anything else?".
* **gap check** for reference words the ASR missed: only if there is voiced audio between
  the neighbouring words do we align them there and score them; otherwise there is nothing
  to hear and they were skipped.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from ..content.loader import ScoringThresholds
from ..speech.audio import AudioClip
from ..speech.base import AlignmentError, Emissions, TranscriptWord
from ..text.similarity import VariantRules, spoken_form
from .prefix import PrefixAlignment

log = logging.getLogger(__name__)


@dataclass
class Evidence:
    index: int
    start: float | None = None
    end: float | None = None
    timing: str | None = None  # asr | aligned_hyp | aligned_ref | gap
    gop: float | None = None  # expected word vs. the audio span (0..1)
    gop_hyp: float | None = None  # what the ASR heard vs. the same span
    no_audio: bool = False  # ASR missed it and there is no speech where it would be
    events: list[str] = field(default_factory=list)


def voiced_seconds(clip: AudioClip, start: float, end: float, level: float = 0.02, frame_s: float = 0.02) -> float:
    """Seconds of speech-like audio in [start, end) (not diluted by surrounding silence)."""
    return voiced_share(clip, start, end, level, frame_s) * max(0.0, min(end, clip.duration) - max(0.0, start))


def voiced_share(clip: AudioClip, start: float, end: float, level: float = 0.02, frame_s: float = 0.02) -> float:
    a, b = max(0, int(start * clip.sr)), min(len(clip.samples), int(end * clip.sr))
    seg = clip.samples[a:b]
    n = max(1, int(clip.sr * frame_s))
    k = len(seg) // n
    if k == 0:
        return 0.0
    rms = np.sqrt((seg[: k * n].astype(np.float64) ** 2).reshape(k, n).mean(axis=1))
    return float((rms > level).mean())


def _safe_gop(em: Emissions, word: str, lang: str, start: float | None, end: float | None) -> float | None:
    if start is None or end is None or end <= start:
        return None
    try:
        return em.gop(word, lang, start, end)
    except Exception:  # pragma: no cover - defensive: scoring must not fail on one word
        log.exception("gop failed for %r", word)
        return None


def hyp_timings(
    hyp: list[TranscriptWord], em: Emissions | None, lang: str, variants: VariantRules | None
) -> list[tuple[float | None, float | None, str]]:
    """Per heard word: (start, end, source). Force-aligns the transcript when possible."""
    base = [(h.start, h.end, "asr") for h in hyp]
    if em is None or not hyp:
        return base
    try:
        spans = em.align([spoken_form(h.text, lang, variants) or h.text for h in hyp], lang)
    except AlignmentError as exc:
        log.info("transcript alignment failed, using ASR times: %s", exc)
        return base
    return [
        (s.start, s.end, "aligned_hyp") if s is not None and s.start is not None else base[j]
        for j, s in enumerate(spans)
    ]


def collect_evidence(
    clip: AudioClip,
    norms: list[str],
    hyp: list[TranscriptWord],
    prefix: PrefixAlignment,
    em: Emissions | None,
    ht: list[tuple[float | None, float | None, str]],
    *,
    lang: str,
    variants: VariantRules | None,
    th: ScoringThresholds,
) -> list[Evidence]:
    """``ht``: per heard word (start, end, source), from ``hyp_timings``."""
    n = len(norms)
    ev = [Evidence(i, events=list(prefix.events.get(i, []))) for i in range(n)]
    last = prefix.last_reached
    spoken = [spoken_form(w, lang, variants) or w for w in norms]

    # 1) reference words with a heard counterpart
    done_merge: set[int] = set()
    for i, hm in prefix.pairs.items():
        if i > last or i in done_merge:
            continue
        starts = [ht[j][0] for j in hm.hyp_indices if ht[j][0] is not None]
        ends = [ht[j][1] for j in hm.hyp_indices if ht[j][1] is not None]
        w0, w1 = (min(starts), max(ends)) if starts and ends else (hm.start, hm.end)
        src = ht[hm.hyp_indices[0]][2]
        if hm.merged_with is not None and em is not None and w0 is not None and w1 is not None:
            a, b = sorted((i, hm.merged_with))
            try:
                sa, sb = em.align([spoken[a], spoken[b]], lang, w0, w1)
            except AlignmentError:
                sa = sb = None
            for k, s in ((a, sa), (b, sb)):
                e = ev[k]
                e.start, e.end = (s.start, s.end) if s is not None else (w0, w1)
                e.timing = "aligned_ref" if s is not None else src
                e.gop = s.score if s is not None else _safe_gop(em, spoken[k], lang, w0, w1)
                e.gop_hyp = 1.0 if hm.sim >= th.sim_read_min else None
            done_merge.update((a, b))
            continue
        e = ev[i]
        e.start, e.end, e.timing = w0, w1, src
        if em is not None:
            e.gop = _safe_gop(em, spoken[i], lang, w0, w1)
            heard = spoken_form(hm.text, lang, variants) or hm.text
            e.gop_hyp = e.gop if heard == spoken[i] else _safe_gop(em, heard, lang, w0, w1)

    # 2) runs of reached reference words the ASR did not hear
    i = 0
    while i <= min(last, n - 1):
        if i in prefix.pairs:
            i += 1
            continue
        j = i
        while j + 1 <= min(last, n - 1) and (j + 1) not in prefix.pairs:
            j += 1
        left = max((ev[k].end for k in range(i) if ev[k].end is not None), default=0.0)
        nxt = [ev[k].start for k in range(j + 1, n) if ev[k].start is not None]
        right = min(nxt) if nxt else clip.duration
        run = list(range(i, j + 1))
        heard_audio = (
            right - left >= th.min_gap_s * len(run) and voiced_seconds(clip, left, right) >= th.gap_voiced_min_s
        )
        if not heard_audio or em is None:
            for k in run:
                ev[k].no_audio = em is not None and not heard_audio
        else:
            try:
                spans = em.align([spoken[k] for k in run], lang, left, right)
            except AlignmentError:
                spans = [None] * len(run)
            for k, s in zip(run, spans, strict=True):
                if s is not None:
                    ev[k].start, ev[k].end, ev[k].timing, ev[k].gop = s.start, s.end, "gap", s.score
        i = j + 1

    # 3) long pause before a word = hesitation (not an error; shown to the teacher)
    prev_end: float | None = None
    for e in ev:
        if e.start is None or e.no_audio:
            continue
        if prev_end is not None and e.start - prev_end > th.hesitation_s and "hesitation" not in e.events:
            e.events.append("hesitation")
        prev_end = e.end if e.end is not None else prev_end
    return ev


def aligner_only_evidence(spans: list, n: int) -> list[Evidence]:
    ev = [Evidence(i) for i in range(n)]
    for s in spans:
        if s is not None and 0 <= s.index < n:
            ev[s.index].start, ev[s.index].end = s.start, s.end
            ev[s.index].gop = s.score
            ev[s.index].timing = "aligned_ref"
    return ev
