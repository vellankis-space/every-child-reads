"""Per-word audio clip bounds for the result page."""

from __future__ import annotations

from collections.abc import Iterable

PRE_S = 0.06  # word onsets are soft: a little audio before the first token
POST_S = 0.12  # release / final vowel continues after the last token


def snippet_bounds(
    timed: Iterable[tuple[int, float | None, float | None]],
    index: int,
    duration: float,
    *,
    pre_s: float = PRE_S,
    post_s: float = POST_S,
) -> tuple[float, float] | None:
    """[start, end) of word ``index``'s clip: its span plus a small margin, never past the
    midpoint to the neighbouring timed words, so the clip cannot contain a neighbour."""
    words = sorted(
        ((i, s, e) for i, s, e in timed if s is not None and e is not None and e > s),
        key=lambda w: (w[1], w[0]),
    )
    pos = next((k for k, w in enumerate(words) if w[0] == index), None)
    if pos is None:
        return None
    _, s, e = words[pos]
    lo = max(0.0, s - pre_s)
    hi = min(duration, e + post_s)
    if pos > 0:
        prev_end = words[pos - 1][2]
        lo = max(lo, min(s, (prev_end + s) / 2))
    if pos + 1 < len(words):
        next_start = words[pos + 1][1]
        hi = min(hi, max(e, (e + next_start) / 2))
    return (round(lo, 3), round(hi, 3)) if hi > lo else None
