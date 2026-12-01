"""Spell digits as words so "5" and "five" match, and so the aligner can say a number."""

from __future__ import annotations

import regex

_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

# Telugu cardinals 0-20 and the tens; enough for early-grade passages.
_TE = {
    0: "సున్నా",
    1: "ఒకటి",
    2: "రెండు",
    3: "మూడు",
    4: "నాలుగు",
    5: "ఐదు",
    6: "ఆరు",
    7: "ఏడు",
    8: "ఎనిమిది",
    9: "తొమ్మిది",
    10: "పది",
    11: "పదకొండు",
    12: "పన్నెండు",
    13: "పదమూడు",
    14: "పద్నాలుగు",
    15: "పదిహేను",
    16: "పదహారు",
    17: "పదిహేడు",
    18: "పద్దెనిమిది",
    19: "పందొమ్మిది",
    20: "ఇరవై",
    30: "ముప్పై",
    40: "నలభై",
    50: "యాభై",
    60: "అరవై",
    70: "డెబ్బై",
    80: "ఎనభై",
    90: "తొంభై",
    100: "వంద",
}
_TE_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")
_NUM = regex.compile(r"^\d{1,4}$")


def _en(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        t, o = divmod(n, 10)
        return _TENS[t] + (f" {_ONES[o]}" if o else "")
    if n < 1000:
        h, r = divmod(n, 100)
        return f"{_ONES[h]} hundred" + (f" {_en(r)}" if r else "")
    th, r = divmod(n, 1000)
    return f"{_en(th)} thousand" + (f" {_en(r)}" if r else "")


def _te(n: int) -> str | None:
    if n in _TE:
        return _TE[n]
    if n < 100:
        t, o = divmod(n, 10)
        tens = _TE.get(t * 10)
        return f"{tens} {_TE[o]}" if tens else None
    return None


def spell_number(word: str, lang: str) -> str:
    """``word`` with a bare number replaced by its spoken form; other words unchanged."""
    w = word.translate(_TE_DIGITS)
    if not _NUM.match(w):
        return word
    n = int(w)
    spoken = _te(n) if lang == "te" else _en(n)
    return spoken or word
