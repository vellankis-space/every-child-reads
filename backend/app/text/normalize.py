"""Unicode normalisation shared by the passage loader, the ASR merge step and the validator."""

from __future__ import annotations

import unicodedata

import regex

ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"}

# Punctuation we strip from word edges. Includes the Indic danda/double danda and typographic quotes.
_EDGE_PUNCT = regex.compile(
    r"^[\p{P}\p{S}\u0964\u0965]+|[\p{P}\p{S}\u0964\u0965]+$",
)
_WS = regex.compile(r"\s+")

SENTENCE_END = regex.compile(r"[.!?\u0964\u0965]+[\"'”’)\]]*$")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def strip_zero_width(text: str) -> str:
    return "".join(ch for ch in text if ch not in ZERO_WIDTH)


def normalize_text(text: str) -> str:
    """NFC + zero-width removal + whitespace collapse. Keeps punctuation (sentence detection)."""
    return _WS.sub(" ", strip_zero_width(nfc(text))).strip()


def normalize_word(word: str, lang: str) -> str:
    """Matching form of a token: NFC, no zero-width chars, no edge punctuation, lowercase (en)."""
    w = _EDGE_PUNCT.sub("", strip_zero_width(nfc(word)))
    if lang == "en":
        w = w.lower().replace("’", "'")
    return w


def is_sentence_end(surface: str) -> bool:
    return bool(SENTENCE_END.search(surface))
