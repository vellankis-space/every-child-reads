"""Tokenisation of passages into alignment units.

The frozen token list stored on a ``Passage`` is produced here exactly once (at seed/save
time) so that every later assessment aligns against the same units.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import regex

from .akshara import segment_aksharas
from .normalize import is_sentence_end, normalize_text, normalize_word

_GRAPHEME = regex.compile(r"\X")


@dataclass
class Token:
    index: int
    surface: str
    norm: str
    units: list[str]  # aksharas (te) or letters (en) of the normalised form
    sentence: int

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> Token:
        return cls(**d)


def tokenize(text: str, lang: str) -> list[Token]:
    """Whitespace tokenisation with per-sentence indices; pure-punctuation tokens are dropped."""
    tokens: list[Token] = []
    sentence = 0
    for raw in normalize_text(text).split(" "):
        norm = normalize_word(raw, lang)
        if norm:
            units = segment_aksharas(norm) if lang == "te" else _GRAPHEME.findall(norm)
            tokens.append(Token(len(tokens), raw, norm, units, sentence))
        if is_sentence_end(raw):
            sentence += 1
    return tokens


def sentence_spans(tokens: list[Token]) -> list[list[int]]:
    """Inclusive [start, end] token-index ranges per sentence."""
    spans: list[list[int]] = []
    for t in tokens:
        if spans and spans[-1][2] == t.sentence:
            spans[-1][1] = t.index
        else:
            spans.append([t.index, t.index, t.sentence])
    return [[s, e] for s, e, _ in spans]


def item_tokens(items: list[str], lang: str) -> list[Token]:
    """Tokens for item_check / word_list passages: one token per item, each its own 'sentence'."""
    out: list[Token] = []
    for i, item in enumerate(items):
        norm = normalize_word(item, lang)
        units = segment_aksharas(norm) if lang == "te" else _GRAPHEME.findall(norm)
        out.append(Token(i, item.strip(), norm, units, i))
    return out
