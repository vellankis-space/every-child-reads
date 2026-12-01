"""Spoken letter check: suggest a mark per letter from one recording of the child reading
the numbered grid aloud. The teacher confirms or overrides each suggestion.

1. One acoustic (CTC) pass over the recording.
2. Closed-set continuous recognition: the audio is explained as a sequence of candidate
   letters (the grid's letters plus letters easily confused with them, ``content/letters.yaml``),
   separated by silence or "something else". Open-vocabulary ASR is unreliable on isolated
   child syllables; a closed set turns it into a far easier choice.
3. The recognised sequence is aligned to the grid in reading order with the same tracking as
   passages (skips, repeats, self-corrections; the final attempt counts).
4. Each letter gets a suggestion - correct / incorrect / skipped / not reached - and a
   confidence: the posterior of the expected letter among the candidates over its span.
   Low-confidence suggestions are ``uncertain`` so the teacher knows to check them.
"""

from __future__ import annotations

import logging

from ..content.loader import ContentStore
from ..models import WordMark
from ..speech.audio import AudioClip
from ..speech.base import Emissions, TranscriptWord
from ..speech.registry import SpeechRegistry, inference_lock
from ..text.normalize import normalize_word
from ..text.tokenize import Token
from .merge import ScoredWord
from .pipeline import ScoringOutput, _Timer
from .prefix import align_hypothesis
from .verify import voiced_seconds

log = logging.getLogger(__name__)


def candidate_letters(items: list[str], lang: str, content: ContentStore) -> list[str]:
    """Grid letters first, then their confusables (each letter once)."""
    cfg = content.letters.lang(lang)
    norm = [normalize_word(x, lang) for x in items]
    out = list(dict.fromkeys(x for x in norm if x))
    for group in cfg.confusables:
        g = [normalize_word(x, lang) for x in group]
        if any(x in out for x in g):
            out += [x for x in g if x and x not in out]
    return out


def spoken_forms(letter: str, lang: str, content: ContentStore) -> list[str]:
    forms = content.letters.lang(lang).spoken.get(letter)
    return list(forms) if forms else [letter]


def score_letters(
    clip: AudioClip,
    tokens: list[Token],
    *,
    lang: str,
    content: ContentStore,
    registry: SpeechRegistry,
    em: Emissions | None = None,
) -> ScoringOutput:
    timer = _Timer()
    cfg = content.letters
    th = content.levels.scoring
    prov = {"rules_version": content.rules_version, "mode": "item_check", **registry.provenance(lang)}
    quality: dict = {"audio_seconds": round(clip.duration, 2)}
    if em is None:
        with inference_lock:
            em = registry.aligner(lang).analyse(clip.samples, clip.sr)
    timer.lap("acoustic")

    letters = candidate_letters([t.surface for t in tokens], lang, content)
    forms: list[str] = []
    form_letter: list[str] = []
    for letter in letters:
        for f in spoken_forms(letter, lang, content):
            forms.append(f)
            form_letter.append(letter)

    segs = em.decode_candidates(forms, lang, cfg.switch_logprob)
    heard = [TranscriptWord(form_letter[ci], a, b) for ci, a, b in segs]
    quality["heard"] = [[h.text, h.start, h.end] for h in heard]
    timer.lap("decode")

    norms = [t.norm for t in tokens]
    prefix = align_hypothesis(
        norms,
        heard,
        lang,
        variants=None,
        match_threshold=0.999,  # a letter matches only itself
        tail_tolerance=0,
        read_threshold=0.999,
        tail_pause_s=1e9,  # no chatter trimming: every recognised letter is an attempt
    )
    # the reached region extends to the last *attempted* grid position (right or wrong)
    attempted = [k for k in prefix.pairs]
    last = max(attempted) if attempted else -1

    words: list[ScoredWord] = []
    for t in tokens:
        i = t.index
        hm = prefix.match_for(i)
        detail: dict = {}
        if prefix.events.get(i):
            detail["events"] = list(prefix.events[i])
        if hm is not None and hm.start is not None and hm.end is not None:
            post = em.candidate_posteriors(forms, lang, hm.start, hm.end)
            by_letter: dict[str, float] = {}
            for p, letter in zip(post, form_letter, strict=True):
                by_letter[letter] = by_letter.get(letter, 0.0) + p
            p_target = by_letter.get(t.norm, 0.0)
            if hm.text == t.norm:
                mark, conf, said = WordMark.read, p_target, None
            else:
                mark, conf, said = WordMark.mispronounced, 1.0 - p_target, hm.text
            if conf < cfg.conf_min:
                mark = WordMark.uncertain
            detail.update({"p_target": round(p_target, 3), "heard_letter": hm.text})
            words.append(ScoredWord(i, t.surface, said, mark.value, hm.start, hm.end, round(conf, 3), detail))
        elif i <= last:
            # Nothing recognised for this letter. If the child said *something* there, we can't
            # name it - leave it for the teacher; silence means it was skipped.
            prev_end = max((m.end for k, m in prefix.pairs.items() if k < i and m.end is not None), default=0.0)
            nxt = [m.start for k, m in prefix.pairs.items() if k > i and m.start is not None]
            next_start = min(nxt) if nxt else clip.duration
            spoke = next_start - prev_end >= 0.2 and voiced_seconds(clip, prev_end, next_start) >= th.gap_voiced_min_s
            mark = WordMark.uncertain if spoke else WordMark.skipped
            words.append(ScoredWord(i, t.surface, None, mark.value, None, None, None, detail))
        else:
            words.append(ScoredWord(i, t.surface, None, WordMark.not_reached.value, None, None, None, detail))
    quality["suggested"] = {m: sum(1 for w in words if w.mark == m) for m in {w.mark for w in words}}
    timer.lap("score")
    return ScoringOutput("done", words, None, quality, timer.total(), " ".join(h.text for h in heard), prov)


SUGGESTION_TO_TEACHER = {
    WordMark.read.value: "correct",
    WordMark.mispronounced.value: "incorrect",
    WordMark.skipped.value: "skipped",
    WordMark.not_reached.value: "unmarked",
    WordMark.uncertain.value: "unmarked",
}
