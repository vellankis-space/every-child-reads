"""Provider-agnostic data types and protocols.

Scoring only ever sees ``WordSpan`` and ``Transcript``; it never imports a model library.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np

SAMPLE_RATE = 16000


class AlignmentError(RuntimeError):
    """Raised when the aligner cannot produce a usable alignment (e.g. audio shorter than text)."""


@dataclass
class WordSpan:
    index: int  # reference token index
    text: str
    start: float | None  # seconds
    end: float | None
    score: float  # 0..1 alignment confidence; 0 when unalignable

    def to_json(self) -> dict:
        return asdict(self)


@dataclass
class TranscriptWord:
    text: str
    start: float | None = None
    end: float | None = None
    conf: float | None = None


@dataclass
class Transcript:
    text: str
    words: list[TranscriptWord] = field(default_factory=list)
    lang: str = ""
    provider: str = ""

    def to_json(self) -> dict:
        return {
            "text": self.text,
            "lang": self.lang,
            "provider": self.provider,
            "words": [asdict(w) for w in self.words],
        }


@dataclass
class ProviderInfo:
    name: str
    kind: str
    model: str
    device: str = ""
    loaded: bool = False
    version: str = ""
    extra: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return asdict(self)


@runtime_checkable
class Aligner(Protocol):
    name: str

    def load(self) -> None: ...

    def info(self) -> ProviderInfo: ...

    def align(self, audio: np.ndarray, sr: int, tokens: list[str], lang: str) -> list[WordSpan]:
        """Force-align ``tokens`` (already normalised reference words) to ``audio``.

        Returns one ``WordSpan`` per token, in order. Raises ``AlignmentError`` when impossible.
        """
        ...

    def analyse(self, audio: np.ndarray, sr: int) -> Emissions:
        """Run the acoustic model once; later alignment / scoring calls reuse the result."""
        ...


@runtime_checkable
class Emissions(Protocol):
    """One recording's acoustic evidence (see ``ctc_aligner.CtcEmissions``)."""

    duration: float

    def align(
        self, words: list[str], lang: str, start_s: float | None = None, end_s: float | None = None
    ) -> list[WordSpan | None]:
        """Align ``words`` in order inside the window; ``None`` for words the model can't spell.
        ``WordSpan.score`` is the goodness of pronunciation (0..1). Raises ``AlignmentError``."""
        ...

    def gop(self, word: str, lang: str, start_s: float, end_s: float) -> float | None:
        """How well ``word`` explains the span compared with anything else (0..1)."""
        ...

    def candidate_posteriors(self, candidates: list[str], lang: str, start_s: float, end_s: float) -> list[float]:
        """Posterior over closed-set candidate texts for one span."""
        ...

    def decode_candidates(
        self, candidates: list[str], lang: str, switch_logprob: float = -2.0
    ) -> list[tuple[int, float, float]]:
        """Recognise the recording as a sequence of candidates: (index, start_s, end_s)."""
        ...


@runtime_checkable
class Transcriber(Protocol):
    name: str

    def load(self) -> None: ...

    def info(self) -> ProviderInfo: ...

    def transcribe(self, audio: np.ndarray, sr: int, lang: str) -> Transcript: ...
