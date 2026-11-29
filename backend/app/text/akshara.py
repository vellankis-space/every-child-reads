"""Telugu akshara (orthographic syllable) segmentation and feature extraction.

Self-contained Unicode-table implementation (no external resource files), covering the
Telugu block U+0C00-U+0C7F. The same feature flags drive the passage validator
(level fit) and the diagnosis module (vattulu / gunintalu / dirgha patterns).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import regex

VIRAMA = "\u0c4d"
ANUSVARA = {"\u0c02", "\u0c04"}  # anusvara, combining anusvara above
VISARGA = "\u0c03"
CANDRABINDU = "\u0c01"
NUKTA = "\u0c3c"
LENGTH_MARKS = {"\u0c55", "\u0c56"}

INDEPENDENT_VOWELS = {chr(c) for c in range(0x0C05, 0x0C15)} | {"\u0c60", "\u0c61"}
LONG_INDEPENDENT_VOWELS = {"\u0c06", "\u0c08", "\u0c0a", "\u0c0f", "\u0c10", "\u0c13", "\u0c14", "\u0c60"}

CONSONANTS = {chr(c) for c in range(0x0C15, 0x0C3A)} | {"\u0c58", "\u0c59", "\u0c5a"}

VOWEL_SIGNS = (
    {chr(c) for c in range(0x0C3E, 0x0C45)}
    | {chr(c) for c in range(0x0C46, 0x0C49)}
    | {chr(c) for c in range(0x0C4A, 0x0C4D)}
    | {"\u0c62", "\u0c63"}
)
LONG_VOWEL_SIGNS = {"\u0c3e", "\u0c40", "\u0c42", "\u0c44", "\u0c47", "\u0c48", "\u0c4b", "\u0c4c"}

ASPIRATED = {"\u0c16", "\u0c18", "\u0c1b", "\u0c1d", "\u0c20", "\u0c22", "\u0c25", "\u0c27", "\u0c2b", "\u0c2d"}
UNASPIRATED_OF = {  # aspirated -> unaspirated counterpart
    "\u0c16": "\u0c15",
    "\u0c18": "\u0c17",
    "\u0c1b": "\u0c1a",
    "\u0c1d": "\u0c1c",
    "\u0c20": "\u0c1f",
    "\u0c22": "\u0c21",
    "\u0c25": "\u0c24",
    "\u0c27": "\u0c26",
    "\u0c2b": "\u0c2a",
    "\u0c2d": "\u0c2c",
}
RETROFLEX_DENTAL_PAIRS = {  # retroflex <-> dental confusions
    "\u0c1f": "\u0c24",
    "\u0c24": "\u0c1f",  # ట/త
    "\u0c20": "\u0c25",
    "\u0c25": "\u0c20",  # ఠ/థ
    "\u0c21": "\u0c26",
    "\u0c26": "\u0c21",  # డ/ద
    "\u0c22": "\u0c27",
    "\u0c27": "\u0c22",  # ఢ/ధ
    "\u0c23": "\u0c28",
    "\u0c28": "\u0c23",  # ణ/న
    "\u0c33": "\u0c32",
    "\u0c32": "\u0c33",  # ళ/ల
}
SIBILANTS = {"\u0c36", "\u0c37", "\u0c38"}  # శ ష స
RA_PAIR = {"\u0c30", "\u0c31"}  # ర ఱ

_GRAPHEME = regex.compile(r"\X")


def is_telugu_char(ch: str) -> bool:
    return "\u0c00" <= ch <= "\u0c7f"


def is_telugu_word(word: str) -> bool:
    letters = [c for c in word if c.isalpha() or is_telugu_char(c)]
    return bool(letters) and sum(is_telugu_char(c) for c in letters) / len(letters) > 0.5


@dataclass
class Akshara:
    text: str
    consonants: list[str] = field(default_factory=list)
    vowel_sign: str | None = None
    independent_vowel: str | None = None
    has_virama_final: bool = False  # cluster ends in virama (pollu / dead consonant)
    has_anusvara: bool = False
    has_visarga: bool = False

    @property
    def is_conjunct(self) -> bool:
        """vattu: two or more consonants fused by virama within one akshara."""
        return len(self.consonants) >= 2

    @property
    def has_vowel_sign(self) -> bool:
        """guninta: consonant carrying an explicit vowel sign (anything but inherent 'a')."""
        return self.vowel_sign is not None

    @property
    def is_long_vowel(self) -> bool:
        if self.vowel_sign is not None:
            return self.vowel_sign in LONG_VOWEL_SIGNS
        if self.independent_vowel is not None:
            return self.independent_vowel in LONG_INDEPENDENT_VOWELS
        return False

    @property
    def base(self) -> str:
        return self.consonants[-1] if self.consonants else (self.independent_vowel or self.text)


def segment_aksharas(word: str) -> list[str]:
    """Split a Telugu word into aksharas. Non-Telugu text falls back to grapheme clusters."""
    if not is_telugu_word(word):
        return _GRAPHEME.findall(word)
    clusters: list[str] = []
    current = ""
    prev_virama = False
    for ch in word:
        if ch in CONSONANTS or ch in INDEPENDENT_VOWELS:
            if current and not prev_virama:
                clusters.append(current)
                current = ""
            current += ch
            prev_virama = False
        elif ch == VIRAMA:
            current += ch
            prev_virama = True
        elif ch in VOWEL_SIGNS or ch in ANUSVARA or ch in {VISARGA, CANDRABINDU, NUKTA} or ch in LENGTH_MARKS:
            current += ch
            prev_virama = False
        else:  # digits, punctuation, Latin letters inside a Telugu word
            if current:
                clusters.append(current)
                current = ""
            clusters.append(ch)
            prev_virama = False
    if current:
        clusters.append(current)
    return clusters


def analyse_akshara(cluster: str) -> Akshara:
    a = Akshara(text=cluster)
    for ch in cluster:
        if ch in CONSONANTS:
            a.consonants.append(ch)
        elif ch in INDEPENDENT_VOWELS:
            a.independent_vowel = ch
        elif ch in VOWEL_SIGNS:
            a.vowel_sign = ch
        elif ch in ANUSVARA:
            a.has_anusvara = True
        elif ch == VISARGA:
            a.has_visarga = True
    a.has_virama_final = cluster.endswith(VIRAMA)
    return a


def analyse_word(word: str) -> list[Akshara]:
    return [analyse_akshara(c) for c in segment_aksharas(word)]


def telugu_metrics(words: list[str]) -> dict:
    """Aggregate akshara statistics for a list of (normalised) Telugu words."""
    total = 0
    conjunct = 0
    vowel_sign = 0
    long_vowel = 0
    anusvara = 0
    consonant_set: set[str] = set()
    per_word: list[int] = []
    for w in words:
        aks = analyse_word(w)
        per_word.append(len(aks))
        for a in aks:
            total += 1
            conjunct += a.is_conjunct
            vowel_sign += a.has_vowel_sign
            long_vowel += a.is_long_vowel
            anusvara += a.has_anusvara
            consonant_set.update(a.consonants)
    n = max(total, 1)
    return {
        "akshara_count": total,
        "avg_aksharas_per_word": round(sum(per_word) / max(len(per_word), 1), 2),
        "max_aksharas_per_word": max(per_word, default=0),
        "conjunct_ratio": round(conjunct / n, 3),
        "vowel_sign_ratio": round(vowel_sign / n, 3),
        "long_vowel_ratio": round(long_vowel / n, 3),
        "anusvara_ratio": round(anusvara / n, 3),
        "unique_consonants": len(consonant_set),
    }
