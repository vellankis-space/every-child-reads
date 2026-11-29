"""Deterministic fake providers for tests and for running the app without models.

``FakeSpeech.script`` can be set by tests to control the hypothesis and per-word alignment scores:

    FakeSpeech.script = {"transcript": "ravi has a red kite", "scores": {3: 0.1}}
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np

from .base import ProviderInfo, Transcript, TranscriptWord, WordSpan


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

    # -- Transcriber -----------------------------------------------------------------------
    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript:
        text = self.script.get("transcript")
        if text is None:
            return Transcript("", [], lang, self.name)
        words = text.split()
        duration = max(len(audio) / sr, 0.5)
        step = duration / max(len(words), 1)
        return Transcript(
            text,
            [TranscriptWord(w, round(i * step, 3), round((i + 1) * step, 3), 0.9) for i, w in enumerate(words)],
            lang,
            self.name,
        )
