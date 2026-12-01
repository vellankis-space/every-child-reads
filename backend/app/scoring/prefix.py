"""ASR-first tracking: align the hypothesis to the reference to find how far the child got,
which reference words have ASR evidence, and what else the child said.

Needleman-Wunsch over words with an orthography-aware similarity, extended for reading:

* **Affine reference gaps** - skipping a whole line is one event, so an unread run costs
  ``GAP_REF_OPEN`` once and ``GAP_REF_EXT`` per further word. Otherwise a later "the" can be
  paired with the "the" inside the skipped line and scatter the skip.
* **Merges** - two reference words against one heard word (Telugu sandhi, "it's"/"it is") and
  one reference word against two heard words (an ASR split), when the joined forms match.
* **Extra words** - heard words left unpaired are classified as a self-correction (an earlier
  or later attempt at the same word; the *final* attempt is the one that is scored, as in
  EGRA/ASER), a repetition of the previous word, or an insertion.
* **Stop-point chatter** - after the last confident match, heard words that follow a long
  pause and don't match are talk after the reading, not substitutions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..speech.base import TranscriptWord
from ..text.similarity import VariantRules, canonical, units, word_similarity

GAP_HYP = -0.35  # an extra heard word (insertion, repetition, noise)
GAP_REF_OPEN = -0.40  # first unread reference word of a run
GAP_REF_EXT = -0.25  # each further unread word in the same run
SUB = -0.15  # pairing two dissimilar words (keeps substitutions in place)
MERGE_WEIGHT = 1.5  # two reference words matched by one heard word

NEG = float("-inf")
M, X, Y = 0, 1, 2  # DP states: ends with a pairing / a reference gap / a hypothesis gap
DIAG, MERGE_REF, MERGE_HYP = 1, 2, 3


@dataclass
class HypMatch:
    hyp_index: int
    text: str
    sim: float
    start: float | None = None
    end: float | None = None
    hyp_indices: list[int] = field(default_factory=list)
    merged_with: int | None = None  # the other reference index when two share one heard word

    def __post_init__(self) -> None:
        if not self.hyp_indices:
            self.hyp_indices = [self.hyp_index]


@dataclass
class PrefixAlignment:
    pairs: dict[int, HypMatch] = field(default_factory=dict)  # ref index -> hypothesis
    last_matched: int | None = None  # last ref index with sim >= match threshold
    last_reached: int = -1  # last ref index we consider attempted
    hyp_used: int = 0
    events: dict[int, list[str]] = field(default_factory=dict)  # ref index -> event names
    extra_hyp: list[int] = field(default_factory=list)  # heard words not paired with a ref word
    trimmed_hyp: list[int] = field(default_factory=list)  # chatter after the reading stopped

    def match_for(self, ref_index: int) -> HypMatch | None:
        return self.pairs.get(ref_index)

    def add_event(self, ref_index: int, name: str) -> None:
        ev = self.events.setdefault(ref_index, [])
        if name not in ev:
            ev.append(name)


# Independent vowel -> dependent vowel sign (అ is the inherent vowel: no sign).
_TE_VOWEL_SIGN = {
    "\u0c05": "",
    "\u0c06": "\u0c3e",
    "\u0c07": "\u0c3f",
    "\u0c08": "\u0c40",
    "\u0c09": "\u0c41",
    "\u0c0a": "\u0c42",
    "\u0c0b": "\u0c43",
    "\u0c0e": "\u0c46",
    "\u0c0f": "\u0c47",
    "\u0c10": "\u0c48",
    "\u0c12": "\u0c4a",
    "\u0c13": "\u0c4b",
    "\u0c14": "\u0c4c",
}


def _is_te_consonant(ch: str) -> bool:
    return "\u0c15" <= ch <= "\u0c39"


def joined_forms(a: str, b: str, lang: str) -> list[str]:
    """Ways two adjacent words are run together when read aloud.

    Always the plain join; for Telugu also vowel sandhi, where the first word's final vowel
    gives way to the second word's initial vowel (అక్కడ + ఒక -> అక్కడొక, ఇది + ఏమి -> ఇదేమి)."""
    forms = [f"{a} {b}"]
    if lang == "te" and a and b and b[0] in _TE_VOWEL_SIGN:
        stem = a
        if not _is_te_consonant(stem[-1]) and len(stem) >= 2 and _is_te_consonant(stem[-2]):
            stem = stem[:-1]  # drop the final vowel sign
        if _is_te_consonant(stem[-1]):
            forms.append(stem + _TE_VOWEL_SIGN[b[0]] + b[1:])
    return forms


def _is_partial(h: str, r: str, lang: str, variants: VariantRules | None) -> bool:
    """A false start: the heard word is a strict, non-trivial prefix of the reference word."""
    ch, cr = canonical(h, lang, variants).replace(" ", ""), canonical(r, lang, variants).replace(" ", "")
    if not ch or len(ch) >= len(cr) or not cr.startswith(ch):
        return False
    return len(units(ch, lang)) >= (1 if lang == "te" else 2)


def align_hypothesis(
    ref: list[str],
    hyp: list[TranscriptWord],
    lang: str,
    *,
    variants: VariantRules | None,
    match_threshold: float,
    tail_tolerance: int = 2,
    read_threshold: float = 0.85,
    tail_pause_s: float = 1.5,
) -> PrefixAlignment:
    n, m = len(ref), len(hyp)
    out = PrefixAlignment()
    if n == 0 or m == 0:
        out.last_reached = -1
        return out

    ht = [h.text for h in hyp]

    def sim(a: str, b: str) -> float:
        return word_similarity(a, b, lang, variants)

    S = [[sim(ref[i], ht[j]) for j in range(m)] for i in range(n)]
    rj = [joined_forms(ref[i], ref[i + 1], lang) for i in range(n - 1)]
    hj = [joined_forms(ht[j], ht[j + 1], lang) for j in range(m - 1)]
    R2 = [[max(sim(f, ht[j]) for f in rj[i]) for j in range(m)] for i in range(n - 1)]
    H2 = [[max(sim(ref[i], f) for f in hj[j]) for j in range(m - 1)] for i in range(n)]

    # D[state][i][j]; B[state][i][j] = (prev_state, move)
    D = [[[NEG] * (m + 1) for _ in range(n + 1)] for _ in range(3)]
    B: list[list[list[tuple[int, int]]]] = [[[(-1, 0)] * (m + 1) for _ in range(n + 1)] for _ in range(3)]
    D[M][0][0] = 0.0

    def best(i: int, j: int) -> tuple[float, int]:
        # priority on ties: reference gap, then pairing, then hypothesis gap (see traceback note)
        cands = [(D[X][i][j], X), (D[M][i][j], M), (D[Y][i][j], Y)]
        return max(cands, key=lambda c: c[0])

    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            if i > 0:  # reference gap (unread word)
                opts = [
                    (D[M][i - 1][j] + GAP_REF_OPEN, M),
                    (D[X][i - 1][j] + GAP_REF_EXT, X),
                    (D[Y][i - 1][j] + GAP_REF_OPEN, Y),
                ]
                v, st = max(opts, key=lambda c: c[0])
                D[X][i][j], B[X][i][j] = v, (st, 0)
            if j > 0:  # hypothesis gap (extra word)
                v, st = best(i, j - 1)
                D[Y][i][j], B[Y][i][j] = v + GAP_HYP, (st, 0)
            cand: list[tuple[float, int, int]] = []
            if i > 0 and j > 0:
                s = S[i - 1][j - 1]
                v, st = best(i - 1, j - 1)
                cand.append((v + (s if s >= match_threshold else SUB), st, DIAG))
            if i > 1 and j > 0 and R2[i - 2][j - 1] >= read_threshold:
                v, st = best(i - 2, j - 1)
                cand.append((v + MERGE_WEIGHT * R2[i - 2][j - 1], st, MERGE_REF))
            if i > 0 and j > 1 and H2[i - 1][j - 2] >= read_threshold:
                v, st = best(i - 1, j - 2)
                cand.append((v + H2[i - 1][j - 2], st, MERGE_HYP))
            if cand:
                v, st, mv = max(cand, key=lambda c: c[0])
                D[M][i][j], B[M][i][j] = v, (st, mv)

    # Semi-global end: the unread reference tail is free. End where the whole hypothesis is
    # consumed with the best score, earliest on ties.
    end_i = max(range(n + 1), key=lambda k: (best(k, m)[0], -k))

    i, j = end_i, m
    state = best(i, j)[1]
    while i > 0 or j > 0:
        prev, mv = B[state][i][j]
        if state == X:
            i -= 1
        elif state == Y:
            j -= 1
        elif mv == DIAG:
            h = hyp[j - 1]
            out.pairs[i - 1] = HypMatch(j - 1, h.text, S[i - 1][j - 1], h.start, h.end)
            i, j = i - 1, j - 1
        elif mv == MERGE_REF:
            h = hyp[j - 1]
            s = R2[i - 2][j - 1]
            out.pairs[i - 2] = HypMatch(j - 1, h.text, s, h.start, h.end, merged_with=i - 1)
            out.pairs[i - 1] = HypMatch(j - 1, h.text, s, h.start, h.end, merged_with=i - 2)
            i, j = i - 2, j - 1
        elif mv == MERGE_HYP:
            a, b = hyp[j - 2], hyp[j - 1]
            out.pairs[i - 1] = HypMatch(j - 2, f"{a.text} {b.text}", H2[i - 1][j - 2], a.start, b.end, [j - 2, j - 1])
            i, j = i - 1, j - 2
        else:  # pragma: no cover - unreachable
            break
        if prev < 0:
            break
        state = prev

    _trim_tail_chatter(out, hyp, match_threshold, read_threshold, tail_pause_s)
    _classify_extras(out, ref, hyp, lang, variants, match_threshold, read_threshold)

    matched = [k for k, v in out.pairs.items() if v.sim >= match_threshold]
    out.last_matched = max(matched) if matched else None
    out.hyp_used = len({h for v in out.pairs.values() for h in v.hyp_indices})
    if out.last_matched is None:
        out.last_reached = -1
    else:
        out.last_reached = min(n - 1, out.last_matched + max(0, tail_tolerance))
    return out


def _trim_tail_chatter(
    out: PrefixAlignment, hyp: list[TranscriptWord], match_threshold: float, read_threshold: float, pause_s: float
) -> None:
    confident = [k for k, v in out.pairs.items() if v.sim >= read_threshold]
    if not confident:
        return
    last_conf = max(confident)
    prev_end = out.pairs[last_conf].end
    cut = False
    for k in sorted(k for k in out.pairs if k > last_conf):
        p = out.pairs[k]
        if not cut and prev_end is not None and p.start is not None and p.start - prev_end > pause_s:
            cut = p.sim < match_threshold
        if cut:
            out.trimmed_hyp.extend(p.hyp_indices)
            del out.pairs[k]
        else:
            prev_end = p.end if p.end is not None else prev_end


def _classify_extras(
    out: PrefixAlignment,
    ref: list[str],
    hyp: list[TranscriptWord],
    lang: str,
    variants: VariantRules | None,
    match_threshold: float,
    read_threshold: float,
) -> None:
    n = len(ref)
    paired_hyp = {h: k for k, v in out.pairs.items() for h in v.hyp_indices}
    if not paired_hyp:
        return
    last_paired_hyp = max(paired_hyp)
    trimmed = set(out.trimmed_hyp)

    def sim(a: str, b: str) -> float:
        return word_similarity(a, b, lang, variants)

    for j, h in enumerate(hyp):
        if j in paired_hyp or j in trimmed or j > last_paired_hyp:
            continue
        out.extra_hyp.append(j)
        earlier = [k for hj, k in paired_hyp.items() if hj < j]
        prev_ref = max(earlier) if earlier else -1
        nxt = prev_ref + 1
        # 1) another attempt at the word just read (final attempt counts)
        if prev_ref >= 0 and sim(h.text, ref[prev_ref]) >= match_threshold:
            p = out.pairs[prev_ref]
            s = sim(h.text, ref[prev_ref])
            if s >= read_threshold and p.sim >= read_threshold:
                out.add_event(prev_ref, "repetition")
            elif p.merged_with is None and len(p.hyp_indices) == 1:
                out.pairs[prev_ref] = HypMatch(j, h.text, s, h.start, h.end)
                out.add_event(prev_ref, "self_correction")
                paired_hyp[j] = prev_ref
            continue
        # 2) an earlier attempt / false start at the next word (a correct one is a repetition)
        if nxt < n and (sim(h.text, ref[nxt]) >= match_threshold or _is_partial(h.text, ref[nxt], lang, variants)):
            final = out.pairs.get(nxt)
            both_right = sim(h.text, ref[nxt]) >= read_threshold and final is not None and final.sim >= read_threshold
            out.add_event(nxt, "repetition" if both_right else "self_correction")
            continue
        # 3) repeating the previous word after a different word
        if prev_ref >= 0 and _is_partial(h.text, ref[prev_ref], lang, variants):
            out.add_event(prev_ref, "repetition")
            continue
        # 4) anything else is an inserted word
        out.add_event(min(nxt, n - 1), "insertion")
