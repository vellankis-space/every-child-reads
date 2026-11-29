"""Build the frozen representation of a passage (tokens, sentence spans, metrics, validation)."""

from __future__ import annotations

from dataclasses import dataclass

from ..text.normalize import normalize_text
from ..text.tokenize import Token, item_tokens, sentence_spans, tokenize
from ..text.validator import ValidationResult, validate_passage
from .loader import ContentStore


@dataclass
class FrozenPassage:
    lang: str
    level: str
    mode: str
    text: str
    items: list[str]
    tokens: list[Token]
    sentences: list[list[int]]
    validation: ValidationResult

    @property
    def tokens_json(self) -> list[dict]:
        return [t.to_json() for t in self.tokens]


def freeze_passage(
    content: ContentStore,
    *,
    lang: str,
    level: str,
    mode: str,
    text: str = "",
    items: list[str] | None = None,
) -> FrozenPassage:
    items = [i.strip() for i in (items or []) if i and i.strip()]
    if mode == "oral_reading":
        clean_text = normalize_text(text)
        tokens = tokenize(clean_text, lang)
        spans = sentence_spans(tokens)
    else:
        clean_text = " ".join(items)
        tokens = item_tokens(items, lang)
        spans = [[t.index, t.index] for t in tokens]
    validation = validate_passage(tokens, lang, level, mode, content.validation_rules, text=clean_text)
    return FrozenPassage(lang, level, mode, clean_text, items, tokens, spans, validation)
