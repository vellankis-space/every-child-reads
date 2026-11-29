"""Text utilities: normalisation, Telugu akshara analysis, tokenisation, similarity, validation."""

from .akshara import Akshara, analyse_word, segment_aksharas, telugu_metrics
from .normalize import nfc, normalize_text, normalize_word, strip_zero_width
from .similarity import VariantRules, word_similarity
from .tokenize import Token, sentence_spans, tokenize
from .validator import ValidationResult, passage_metrics, validate_passage

__all__ = [
    "Akshara",
    "Token",
    "ValidationResult",
    "VariantRules",
    "analyse_word",
    "nfc",
    "normalize_text",
    "normalize_word",
    "passage_metrics",
    "segment_aksharas",
    "sentence_spans",
    "strip_zero_width",
    "telugu_metrics",
    "tokenize",
    "validate_passage",
    "word_similarity",
]
