"""Deterministic fake providers for tests and for running the app without models.

``FakeSpeech.script`` can be set by tests to control what is "heard":

    FakeSpeech.script = {
        "transcript": "ravi has a red kite",  # ASR output, spread evenly over the clip
        "times": [[0.0, 0.3], ...],            # optional explicit word times for the transcript
        "gop": {"kite": 0.1},                  # goodness of pronunciation per expected word
        "default_gop": 0.05,                   # for words not in the transcript and not in "gop"
        "scores": {3: 0.1},                    # aligner-only mode: score per passage index
        "default_score": 0.9,
        "letters": ["a", "b", None],           # spoken-letter segments (None = unclear)
    }

The fake acoustic model "hears" the transcript: an expected word scores 0.95 in a span where
the transcript has that word, otherwise ``gop`` / ``default_gop``.
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np

from .base import ProviderInfo, Transcript, TranscriptWord, WordSpan


def _norm(w: str) -> str:
    return w.lower().strip(".,!?;:\"'")


class FakeEmissions:
    def __init__(self, duration: float, script: dict, heard: list[TranscriptWord]):
        self.duration = duration
        self.script = script
        self.heard = heard

    def _score(self, word: str, start: float, end: float) -> float:
        gops: dict = self.script.get("gop", {})
        if word in gops:
            return float(gops[word])
        for h in self.heard:
            if (
                h.start is not None
                and h.end is not None
                and h.start < end
                and h.end > start
                and _norm(h.text) == _norm(word)
            ):
                return 0.95
        return float(self.script.get("default_gop", 0.05))

    def align(self, words, lang, start_s=None, end_s=None, **_):
        same = len(words) == len(self.heard) and all(
            _norm(w) == _norm(h.text) or " " in w for w, h in zip(words, self.heard, strict=False)
        )
        if start_s is None and end_s is None and self.heard and same:
            # aligning the transcript itself: keep the scripted word times (real pauses)
            return [
                WordSpan(i, w, h.start, h.end, self._score(w, h.start or 0.0, h.end or 0.0))
                for i, (w, h) in enumerate(zip(words, self.heard, strict=True))
            ]
        s0 = 0.0 if start_s is None else start_s
        s1 = self.duration if end_s is None else end_s
        step = (s1 - s0) / max(len(words), 1)
        whole = start_s is None and end_s is None and "scores" in self.script
        scores: dict = self.script.get("scores", {})
        default = float(self.script.get("default_score", 0.9))
        out = []
        for i, w in enumerate(words):
            a, b = round(s0 + i * step, 3), round(s0 + (i + 1) * step, 3)
            sc = float(scores.get(i, default)) if whole else self._score(w, a, b)
            out.append(WordSpan(i, w, a, b, sc))
        return out

    def gop(self, word, lang, start_s, end_s):
        return self._score(word, start_s, end_s)

    def _letter_segments(self) -> list[tuple[str | None, float, float]]:
        said = self.script.get("letters", [])
        step = self.duration / max(len(said), 1)
        return [(x, round(i * step, 3), round((i + 1) * step, 3)) for i, x in enumerate(said)]

    def decode_candidates(self, candidates, lang, switch_logprob=-2.0):
        out = []
        for said, a, b in self._letter_segments():
            if said is None:
                continue
            idx = next((i for i, c in enumerate(candidates) if _norm(c) == _norm(said)), None)
            if idx is not None:
                out.append((idx, a, b))
        return out

    def candidate_posteriors(self, candidates, lang, start_s, end_s):
        said = next((x for x, a, b in self._letter_segments() if a < end_s and b > start_s), None)
        unclear = self.script.get("unclear", [])
        if said is None:
            return [1.0 / max(len(candidates), 1)] * len(candidates)
        hi = 0.5 if said in unclear else 0.97
        rest = (1 - hi) / max(len(candidates) - 1, 1)
        return [hi if _norm(c) == _norm(said) else rest for c in candidates]


class FakeSpeech:
    """Acts as both ``Aligner`` and ``Transcriber``."""

    name = "fake"
    script: ClassVar[dict] = {}

    def __init__(self, name: str = "fake", **_: object):
        self.name = name
        self._loaded = False

    def load(self) -> None:
        self._loaded = True

    def info(self) -> ProviderInfo:
        return ProviderInfo(self.name, "fake", "fake", "cpu", self._loaded, "0")

    # -- Aligner ---------------------------------------------------------------------------
    def align(self, audio: np.ndarray, sr: int, tokens: list[str], lang: str) -> list[WordSpan]:
        duration = max(len(audio) / sr, 0.5)
        n = max(len(tokens), 1)
        step = duration / n
        scores: dict[int, float] = self.script.get("scores", {})
        default = float(self.script.get("default_score", 0.9))
        spans = []
        for i, tok in enumerate(tokens):
            s = scores.get(i, default)
            spans.append(WordSpan(i, tok, round(i * step, 3), round((i + 1) * step, 3), s))
        return spans

    def analyse(self, audio: np.ndarray, sr: int) -> FakeEmissions:
        duration = max(len(audio) / sr, 0.5)
        return FakeEmissions(duration, self.script, self.transcribe(audio, sr, "").words)

    # -- Transcriber -----------------------------------------------------------------------
    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript:
        text = self.script.get("transcript")
        if text is None:
            return Transcript("", [], lang, self.name)
        words = text.split()
        duration = max(len(audio) / sr, 0.5)
        times = self.script.get("times")
        if times:
            tw = [TranscriptWord(w, float(t[0]), float(t[1]), 0.9) for w, t in zip(words, times, strict=True)]
        else:
            step = duration / max(len(words), 1)
            tw = [TranscriptWord(w, round(i * step, 3), round((i + 1) * step, 3), 0.9) for i, w in enumerate(words)]
        return Transcript(text, tw, lang, self.name)
