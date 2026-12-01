"""Orthography-aware word similarity.

ASR output for Telugu legitimately varies in spelling (anusvara vs. homorganic nasal,
long/short vowel drift, zero-width joiners). Comparing raw strings would mark such words as
errors the child did not make. We therefore (1) apply equivalence rules from
``content/variants_te.yaml`` to both sides and (2) measure normalised Levenshtein similarity
over akshara sequences rather than code points.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import regex
from rapidfuzz.distance import Levenshtein

from .akshara import segment_aksharas
from .normalize import normalize_word
from .numbers import spell_number


@dataclass
class VariantRules:
    """Compiled regex substitution rules, applied in order."""

    rules: list[tuple[regex.Pattern, str]] = field(default_factory=list)

    @classmethod
    def from_list(cls, items: list[dict]) -> VariantRules:
        compiled = []
        for item in items or []:
            compiled.append((regex.compile(item["pattern"]), item.get("replace", "")))
        return cls(compiled)

    def apply(self, word: str) -> str:
        for pat, repl in self.rules:
            word = pat.sub(repl, word)
        return word


EMPTY_RULES = VariantRules()


def canonical(word: str, lang: str, variants: VariantRules | None = None) -> str:
    """Matching form: normalised, numbers spelled out, language variant rules applied.

    Multi-word inputs (two joined hypothesis words) are canonicalised word by word."""
    parts = [spell_number(normalize_word(p, lang), lang) for p in word.split()]
    rules = variants or EMPTY_RULES
    return " ".join(rules.apply(p) for p in parts if p)


def spoken_form(word: str, lang: str, variants: VariantRules | None = None) -> str:
    """What the acoustic model should expect to hear: the normalised word with numbers spelled
    out and hyphens as spaces. Matching rules (``variants``) are NOT applied - they make two
    spellings compare equal, they are not pronunciations (``ఉన్నాయి`` must stay ``ఉన్నాయి``)."""
    del variants
    parts = [spell_number(normalize_word(p, lang), lang) for p in word.replace("-", " ").split()]
    return " ".join(p for p in parts if p)


def units(word: str, lang: str) -> list[str]:
    return segment_aksharas(word) if lang == "te" else list(word)


def word_similarity(a: str, b: str, lang: str, variants: VariantRules | None = None) -> float:
    """Similarity in [0, 1]; 1.0 means orthographically equivalent after variant rules."""
    # spaces are not pronounced: "it's" ~ "it is", "ice-cream" ~ "ice cream", sandhi joins
    ca = canonical(a, lang, variants).replace(" ", "")
    cb = canonical(b, lang, variants).replace(" ", "")
    if not ca or not cb:
        return 0.0
    if ca == cb:
        return 1.0
    ua, ub = units(ca, lang), units(cb, lang)
    unit_sim = Levenshtein.normalized_similarity(ua, ub)
    char_sim = Levenshtein.normalized_similarity(ca, cb)
    # Akshara-level distance is the pedagogically meaningful one; character level softens
    # the penalty when a single vowel sign differs inside a long word.
    return round(0.6 * unit_sim + 0.4 * char_sim, 4)
