"""Recurring error-pattern detection (akshara-level for Telugu, grapheme-level for English).

Only words with ASR evidence of *what was said instead* (substituted / mispronounced) are
examined; a pattern is reported when it recurs ``min_count`` times.
"""

from __future__ import annotations

import difflib
import re
from collections import defaultdict

from ..content.loader import ContentStore, PatternDef
from ..models import WordMark
from ..scoring.merge import ScoredWord
from ..text import akshara as ak

DIAGNOSABLE = {WordMark.substituted.value, WordMark.mispronounced.value}


# ---------------------------------------------------------------------------------------
# Telugu detectors: operate on (expected_akshara, heard_akshara | None) pairs
# ---------------------------------------------------------------------------------------


def _pairs_te(expected: str, heard: str) -> list[tuple[ak.Akshara, ak.Akshara | None]]:
    e_units = ak.segment_aksharas(expected)
    h_units = ak.segment_aksharas(heard)
    sm = difflib.SequenceMatcher(a=e_units, b=h_units, autojunk=False)
    pairs: list[tuple[ak.Akshara, ak.Akshara | None]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        exp = [ak.analyse_akshara(u) for u in e_units[i1:i2]]
        got = [ak.analyse_akshara(u) for u in h_units[j1:j2]]
        for k, e in enumerate(exp):
            pairs.append((e, got[k] if k < len(got) else None))
    return pairs


def _d_conjunct(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    return e.is_conjunct and (h is None or not h.is_conjunct or h.consonants != e.consonants)


def _d_vowel_sign(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    if h is None:
        return e.has_vowel_sign
    return e.consonants == h.consonants and e.vowel_sign != h.vowel_sign and not _d_vowel_length(e, h)


_LENGTH_PAIRS = {
    "\u0c3f": "\u0c40",
    "\u0c40": "\u0c3f",  # ి / ీ
    "\u0c41": "\u0c42",
    "\u0c42": "\u0c41",  # ు / ూ
    "\u0c46": "\u0c47",
    "\u0c47": "\u0c46",  # ె / ే
    "\u0c4a": "\u0c4b",
    "\u0c4b": "\u0c4a",  # ొ / ో
}


def _d_vowel_length(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    if h is None or e.consonants != h.consonants or not e.consonants:
        return False
    # inherent short 'a' (no sign) vs long 'aa' sign ా
    if {e.vowel_sign, h.vowel_sign} == {None, "\u0c3e"}:
        return True
    if e.vowel_sign is None or h.vowel_sign is None:
        return False
    return _LENGTH_PAIRS.get(e.vowel_sign) == h.vowel_sign


def _d_anusvara(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    return e.has_anusvara != (h.has_anusvara if h else False) and (h is None or e.consonants == h.consonants)


def _d_aspiration(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    if h is None or not e.consonants or not h.consonants:
        return False
    eb, hb = e.base, h.base
    return (eb in ak.ASPIRATED and ak.UNASPIRATED_OF.get(eb) == hb) or (
        hb in ak.ASPIRATED and ak.UNASPIRATED_OF.get(hb) == eb
    )


def _d_retroflex_dental(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    if h is None or not e.consonants or not h.consonants:
        return False
    return ak.RETROFLEX_DENTAL_PAIRS.get(e.base) == h.base


def _d_sibilant(e: ak.Akshara, h: ak.Akshara | None) -> bool:
    if h is None or not e.consonants or not h.consonants:
        return False
    return e.base in ak.SIBILANTS and h.base in ak.SIBILANTS and e.base != h.base


TE_DETECTORS = {
    "conjunct": _d_conjunct,
    "vowel_sign": _d_vowel_sign,
    "vowel_length": _d_vowel_length,
    "anusvara": _d_anusvara,
    "aspiration": _d_aspiration,
    "retroflex_dental": _d_retroflex_dental,
    "sibilant": _d_sibilant,
}


# ---------------------------------------------------------------------------------------
# English detectors: operate on whole words
# ---------------------------------------------------------------------------------------

_VOWELS = "aeiou"


def _en_blend(expected: str, heard: str, data: dict) -> bool:
    for c in data.get("clusters", []):
        if (expected.startswith(c) and not heard.startswith(c)) or (expected.endswith(c) and not heard.endswith(c)):
            return True
    return False


def _en_digraph(expected: str, heard: str, data: dict) -> bool:
    return any(d in expected and d not in heard for d in data.get("digraphs", []))


def _en_silent_e(expected: str, heard: str, _data: dict) -> bool:
    return bool(re.fullmatch(rf"[^{_VOWELS}]*[{_VOWELS}][^{_VOWELS}]e", expected)) and heard != expected


def _en_sight_word(expected: str, heard: str, data: dict) -> bool:
    return expected in set(data.get("words", [])) and heard != expected


def _en_ending(expected: str, heard: str, data: dict) -> bool:
    for s in data.get("suffixes", []):
        if expected.endswith(s) and len(expected) > len(s) + 1 and not heard.endswith(s):
            stem = expected[: -len(s)]
            if heard.startswith(stem[: max(2, len(stem) - 1)]):
                return True
    return False


EN_DETECTORS = {
    "en_blend": _en_blend,
    "en_digraph": _en_digraph,
    "en_silent_e": _en_silent_e,
    "en_sight_word": _en_sight_word,
    "en_ending": _en_ending,
}


# ---------------------------------------------------------------------------------------


def _word_patterns(expected: str, heard: str, lang: str, defs: list[PatternDef]) -> set[str]:
    hits: set[str] = set()
    if lang == "te":
        pairs = _pairs_te(expected, heard)
        for p in defs:
            fn = TE_DETECTORS.get(p.detector)
            if fn and any(fn(e, h) for e, h in pairs):
                hits.add(p.id)
    else:
        e, h = expected.lower(), heard.lower()
        for p in defs:
            fn = EN_DETECTORS.get(p.detector)
            if fn and fn(e, h, p.data):
                hits.add(p.id)
    return hits


def detect_patterns(words: list[ScoredWord], lang: str, content: ContentStore) -> list[dict]:
    cfg = content.patterns[lang]
    counts: dict[str, int] = defaultdict(int)
    examples: dict[str, list[dict]] = defaultdict(list)
    for w in words:
        if w.mark not in DIAGNOSABLE or not w.heard:
            continue
        for pid in _word_patterns(w.expected, w.heard, lang, cfg.patterns):
            counts[pid] += 1
            if len(examples[pid]) < 4:
                examples[pid].append({"expected": w.expected, "heard": w.heard, "index": w.index})
    by_id = cfg.by_id()
    out = []
    for pid, c in sorted(counts.items(), key=lambda kv: -kv[1]):
        if c < cfg.min_count:
            continue
        p = by_id[pid]
        out.append(
            {
                "id": pid,
                "count": c,
                "label": p.label.model_dump(),
                "description": p.description.model_dump(),
                "tip": p.tip.model_dump(),
                "drill_key": p.drill_key,
                "examples": examples[pid],
            }
        )
    return out
