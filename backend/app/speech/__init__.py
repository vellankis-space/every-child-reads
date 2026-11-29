"""Speech providers (alignment + ASR) behind a small, swappable interface."""

from .base import Aligner, AlignmentError, Transcriber, Transcript, TranscriptWord, WordSpan
from .registry import SpeechRegistry, get_registry

__all__ = [
    "Aligner",
    "AlignmentError",
    "SpeechRegistry",
    "Transcriber",
    "Transcript",
    "TranscriptWord",
    "WordSpan",
    "get_registry",
]
