"""ASR-first prefix detection: align the hypothesis to the reference to find how far the
child got, and which reference words have ASR evidence (match / near-match / substitution).

Needleman–Wunsch over words with an orthography-aware similarity; insertions in the
hypothesis (repetitions, self-corrections, noise) are simply skipped.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..speech.base import TranscriptWord
from ..text.similarity import VariantRules, word_similarity

GAP = -0.35  # penalty for an unmatched reference or hypothesis word
SUB = -0.15  # reward for pairing two dissimilar words (keeps substitutions in place)


@dataclass
class HypMatch:
    hyp_index: int
    text: str
    sim: float
    start: float | None = None
    end: float | None = None


@dataclass
class PrefixAlignment:
    pairs: dict[int, HypMatch] = field(default_factory=dict)  # ref index -> hypothesis
    last_matched: int | None = None  # last ref index with sim >= match threshold
    last_reached: int = -1  # last ref index we consider attempted
    hyp_used: int = 0

    def match_for(self, ref_index: int) -> HypMatch | None:
        return self.pairs.get(ref_index)


def align_hypothesis(
    ref: list[str],
    hyp: list[TranscriptWord],
    lang: str,
    *,
    variants: VariantRules | None,
    match_threshold: float,
    tail_tolerance: int = 2,
) -> PrefixAlignment:
    n, m = len(ref), len(hyp)
    out = PrefixAlignment()
    if n == 0:
        return out
    if m == 0:
        out.last_reached = -1
        return out

    hyp_text = [h.text for h in hyp]
    sim = [[word_similarity(ref[i], hyp_text[j], lang, variants) for j in range(m)] for i in range(n)]

    # DP tables
    neg = float("-inf")
    dp = [[neg] * (m + 1) for _ in range(n + 1)]
    back = [[0] * (m + 1) for _ in range(n + 1)]  # 1=diag, 2=up(ref gap), 3=left(hyp gap)
    dp[0][0] = 0.0
    for i in range(1, n + 1):
        dp[i][0] = dp[i - 1][0] + GAP
        back[i][0] = 2
    for j in range(1, m + 1):
        dp[0][j] = dp[0][j - 1] + GAP
        back[0][j] = 3
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = sim[i - 1][j - 1]
            pair = s if s >= match_threshold else SUB
            diag = dp[i - 1][j - 1] + pair
            up = dp[i - 1][j] + GAP
            left = dp[i][j - 1] + GAP
            best = max(diag, up, left)
            dp[i][j] = best
            # Tie-break (traceback runs end -> start): prefer a reference gap over a pairing so a
            # substitution attaches to the *earliest* reference word it could replace, e.g.
            # "the cat is black" / "the dog black" -> cat~dog, "is" skipped (not cat skipped, is~dog).
            back[i][j] = 2 if best == up else (1 if best == diag else 3)

    # Semi-global end: the child may stop anywhere, so the unread reference tail is free.
    # End the alignment at the reference position with the best score once the whole
    # hypothesis is consumed (earliest on ties). Without this, every trailing reference gap
    # costs the same wherever a substitution sits, and it drifts to an arbitrary later word.
    end_i = max(range(n + 1), key=lambda k: (dp[k][m], -k))

    # traceback
    i, j = end_i, m
    while i > 0 or j > 0:
        move = back[i][j]
        if move == 1:
            h = hyp[j - 1]
            out.pairs[i - 1] = HypMatch(j - 1, h.text, sim[i - 1][j - 1], h.start, h.end)
            i, j = i - 1, j - 1
        elif move == 2:
            i -= 1
        else:
            j -= 1

    matched = [k for k, v in out.pairs.items() if v.sim >= match_threshold]
    out.last_matched = max(matched) if matched else None
    out.hyp_used = len(out.pairs)
    if out.last_matched is None:
        out.last_reached = -1
    else:
        out.last_reached = min(n - 1, out.last_matched + max(0, tail_tolerance))
    return out
