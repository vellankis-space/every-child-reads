"""Model-agnostic CTC algorithms on a log-probability matrix (numpy only, no torch).

Every CTC acoustic model we use (MMS wav2vec2, IndicConformer, Parakeet-CTC) produces a
``[frames, vocab]`` matrix of log-probabilities. Everything the scorer needs is computed from
that matrix here:

* ``forced_align`` - Viterbi alignment of a word sequence, with optional penalised ``<star>``
  (garbage) units between words that absorb repetitions, false starts and noise. A star costs
  ``star_logprob`` per frame, so it only wins where the audio fits no reference token; the old
  cost-free star took *every* frame and shrank each word to its letter peaks (clip-timing bug).
* ``word_bounds`` - per-word frame ranges, padded into the surrounding silence but never past
  the midpoint to the neighbouring word, so a word's clip never contains its neighbour.
* ``path_score`` / ``gop`` - goodness-of-pronunciation: how well the expected tokens explain a
  span compared with the best unconstrained path (segmentation-free GOP style).
* ``candidate_logliks`` - closed-set scoring of several texts over one span (letters).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

STAR = -1  # unit id of the optional garbage token
NEG = -1e30


@dataclass
class WordUnits:
    """Token ids of one word (empty when the model cannot spell it)."""

    tokens: list[int]


@dataclass
class FrameSpan:
    start: int  # first frame (inclusive)
    end: int  # last frame (exclusive)
    core_start: int  # first frame of the word's own tokens
    core_end: int  # one past the last token frame
    score: float  # mean per-frame probability of the forced path inside the core span


def _graph(units: list[int], blank: int, vocab: int) -> tuple[np.ndarray, np.ndarray, list[int], list[int]]:
    """CTC topology: blank, u0, blank, u1, ..., blank. Returns labels, padded predecessors,
    allowed start states and allowed end states. Star units are optional (can be bypassed)."""
    n = len(units)
    S = 2 * n + 1
    labels = np.full(S, blank, dtype=np.int64)
    for k, u in enumerate(units):
        labels[2 * k + 1] = vocab if u == STAR else u
    preds: list[list[int]] = [[] for _ in range(S)]
    for s in range(1, S):
        preds[s].append(s - 1)
        if s % 2 == 1 and s >= 3:
            k = (s - 1) // 2
            if units[k - 1] != units[k]:
                preds[s].append(s - 2)
    for k, u in enumerate(units):
        if u != STAR:
            continue
        t = 2 * k + 1
        if t + 1 < S:
            preds[t + 1].append(t - 1)  # blank before -> blank after
        if t + 2 < S:
            preds[t + 2].append(t - 1)  # blank before -> next token
            if t - 2 >= 0 and units[k - 1] != units[k + 1]:
                preds[t + 2].append(t - 2)  # previous token -> next token
    width = max(len(p) for p in preds) + 1
    P = np.full((S, width), S, dtype=np.int64)  # S = sentinel index pointing at -inf
    for s in range(S):
        row = [s, *preds[s]]
        P[s, : len(row)] = row
    starts = [0, 1] if n else [0]
    if n >= 2 and units[0] == STAR:
        starts += [2, 3]
    ends = [S - 1, S - 2] if n else [S - 1]
    if n >= 2 and units[-1] == STAR:
        ends += [S - 3, S - 4]
    return labels, P, starts, ends


def _with_star(logp: np.ndarray, star_logprob: float) -> np.ndarray:
    return np.concatenate([logp, np.full((logp.shape[0], 1), star_logprob, dtype=logp.dtype)], axis=1)


def viterbi(
    logp: np.ndarray, units: list[int], blank: int, star_logprob: float = -3.0
) -> tuple[float, np.ndarray] | None:
    """Best CTC path. Returns (log-prob, state per frame) or ``None`` when infeasible."""
    T, V = logp.shape
    if not units:
        return float(logp[:, blank].sum()), np.zeros(T, dtype=np.int64)
    labels, P, starts, ends = _graph(units, blank, V)
    E = _with_star(logp, star_logprob)[:, labels]  # [T, S]
    S = len(labels)
    dp = np.full(S, NEG)
    dp[starts] = E[0, starts]
    bp = np.zeros((T, S), dtype=np.int32)
    rows = np.arange(S)
    for t in range(1, T):
        ext = np.append(dp, NEG)
        cand = ext[P]
        arg = cand.argmax(axis=1)
        best = cand[rows, arg]
        bp[t] = P[rows, arg]
        dp = best + E[t]
    end_scores = dp[ends]
    k = int(end_scores.argmax())
    if end_scores[k] <= NEG / 2:
        return None
    state = ends[k]
    path = np.empty(T, dtype=np.int64)
    for t in range(T - 1, -1, -1):
        path[t] = state
        state = bp[t, state]
    return float(end_scores[k]), path


def forced_align(
    logp: np.ndarray,
    words: list[WordUnits],
    blank: int,
    *,
    star_between: bool = True,
    star_edges: bool = True,
    star_logprob: float = -3.0,
    pad_frames: int = 6,
) -> list[FrameSpan | None]:
    """Align ``words`` (in order) to ``logp``. Words without tokens get ``None``.

    Raises ``ValueError`` when the audio has fewer frames than the text needs.
    """
    units: list[int] = []
    owner: list[int] = []  # word index per unit (-1 for star)
    alignable = [i for i, w in enumerate(words) if w.tokens]
    for pos, i in enumerate(alignable):
        if (pos == 0 and star_edges) or (pos > 0 and star_between):
            units.append(STAR)
            owner.append(-1)
        for tok in words[i].tokens:
            units.append(tok)
            owner.append(i)
    if alignable and star_edges:
        units.append(STAR)
        owner.append(-1)
    out: list[FrameSpan | None] = [None] * len(words)
    if not alignable:
        return out
    res = viterbi(logp, units, blank, star_logprob)
    if res is None:
        raise ValueError(f"audio too short for text ({logp.shape[0]} frames for {len(units)} units)")
    _, path = res
    T = logp.shape[0]
    unit_of_frame = np.where(path % 2 == 1, (path - 1) // 2, -1)
    owner_arr = np.array(owner)
    word_of_frame = np.where(unit_of_frame >= 0, owner_arr[np.maximum(unit_of_frame, 0)], -1)
    is_blank = path % 2 == 0
    lab = _labels_for(path, units, blank, logp.shape[1])
    frame_lp = np.where(lab == logp.shape[1], 0.0, logp[np.arange(T), np.minimum(lab, logp.shape[1] - 1)])
    probs = np.exp(frame_lp)

    cores: dict[int, tuple[int, int]] = {}
    for i in alignable:
        idx = np.flatnonzero(word_of_frame == i)
        if len(idx):
            cores[i] = (int(idx[0]), int(idx[-1]) + 1)
    order = [i for i in alignable if i in cores]
    for n_i, i in enumerate(order):
        c0, c1 = cores[i]
        prev_end = cores[order[n_i - 1]][1] if n_i > 0 else 0
        next_start = cores[order[n_i + 1]][0] if n_i + 1 < len(order) else T
        # blank run immediately before / after the core
        b0 = c0
        while b0 > prev_end and is_blank[b0 - 1]:
            b0 -= 1
        b1 = c1
        while b1 < next_start and is_blank[b1]:
            b1 += 1
        before = c0 - b0
        after = b1 - c1
        if n_i > 0:
            before = min(before, (c0 - prev_end) // 2)
        if n_i + 1 < len(order):
            after = min(after, (next_start - c1) // 2)
        s0 = c0 - min(before, pad_frames)
        s1 = c1 + min(after, pad_frames)
        score = float(probs[c0:c1].mean()) if c1 > c0 else 0.0
        out[i] = FrameSpan(s0, s1, c0, c1, score)
    return out


def _labels_for(path: np.ndarray, units: list[int], blank: int, vocab: int) -> np.ndarray:
    lab = np.full(len(path), blank, dtype=np.int64)
    tok = path % 2 == 1
    u = np.array(units)[(path[tok] - 1) // 2]
    lab[tok] = np.where(u == STAR, vocab, u)
    return lab


def free_score(logp: np.ndarray) -> float:
    """Log-prob of the best unconstrained frame-wise path (upper bound for any text)."""
    return float(logp.max(axis=1).sum()) if len(logp) else 0.0


def path_score(logp: np.ndarray, tokens: list[int], blank: int) -> float | None:
    """Best forced-path log-prob of ``tokens`` over the whole span (no garbage allowed)."""
    if not tokens:
        return None
    res = viterbi(logp, tokens, blank)
    return None if res is None else res[0]


def gop(logp: np.ndarray, tokens: list[int], blank: int) -> float:
    """Goodness of pronunciation in [0, 1]: exp of the per-token log-prob gap between the forced
    path for ``tokens`` and the best free path over the same frames. 1 = the expected text is
    the best explanation of the audio; near 0 = something else was said."""
    forced = path_score(logp, tokens, blank)
    if forced is None:
        return 0.0
    gap = forced - free_score(logp)
    return float(np.exp(gap / max(len(tokens), 1)))


def candidate_logliks(logp: np.ndarray, candidates: list[list[int]], blank: int) -> list[float | None]:
    """Forced-path log-likelihood of each candidate over the same frames (closed-set scoring)."""
    return [path_score(logp, toks, blank) for toks in candidates]


def softmax(xs: list[float | None]) -> list[float]:
    vals = np.array([x if x is not None else NEG for x in xs], dtype=np.float64)
    if not len(vals) or vals.max() <= NEG / 2:
        return [0.0] * len(vals)
    e = np.exp(vals - vals.max())
    return (e / e.sum()).tolist()


def encode_pieces(word: str, pieces: dict[str, int], *, word_start: str = "▁") -> list[int]:
    """Spell ``word`` with the fewest vocabulary pieces (SentencePiece-like). The first piece
    carries the word-start marker. Characters the vocabulary cannot spell are dropped."""
    if not word:
        return []
    text = word_start + word
    n = len(text)
    max_len = max((len(p) for p in pieces), default=1)
    best: list[tuple[int, list[int]] | None] = [None] * (n + 1)
    best[0] = (0, [])
    for i in range(n):
        if best[i] is None:
            continue
        cost, ids = best[i]
        matched = False
        for L in range(min(max_len, n - i), 0, -1):
            piece = text[i : i + L]
            pid = pieces.get(piece)
            if pid is None:
                continue
            matched = True
            cand = (cost + 1, ids + [pid])
            cur = best[i + L]
            if cur is None or cand[0] < cur[0]:
                best[i + L] = cand
        if not matched:  # skip an unspellable character
            cur = best[i + 1]
            if cur is None or cost < cur[0]:
                best[i + 1] = (cost, ids)
    return best[n][1] if best[n] is not None else []


def encode_all(word: str, pieces: dict[str, int], *, word_start: str = "\u2581", limit: int = 48) -> list[list[int]]:
    """Every way to spell ``word`` with vocabulary pieces (fewest pieces first, at most ``limit``).

    A CTC model may prefer a different segmentation than the shortest one, so scoring takes the
    best over all of them; otherwise a correctly read word can score near zero."""
    if not word:
        return []
    text = word_start + word
    n = len(text)
    max_len = max((len(p) for p in pieces), default=1)
    # reachable[i]: can text[i:] be spelled (ignoring unknown chars, which are skipped)?
    out: list[list[int]] = []

    def rec(i: int, acc: list[int]) -> None:
        if len(out) >= limit * 4:
            return
        if i == n:
            out.append(list(acc))
            return
        matched = False
        for L in range(min(max_len, n - i), 0, -1):
            pid = pieces.get(text[i : i + L])
            if pid is None:
                continue
            matched = True
            acc.append(pid)
            rec(i + L, acc)
            acc.pop()
        if not matched:
            rec(i + 1, acc)

    rec(0, [])
    uniq = {tuple(x) for x in out if x}
    return [list(x) for x in sorted(uniq, key=lambda x: (len(x), x))][:limit]


def best_gop(logp: np.ndarray, spellings: list[list[int]], blank: int) -> float:
    """``gop`` maximised over alternative spellings of the same text."""
    return max((gop(logp, toks, blank) for toks in spellings if toks), default=0.0)


def best_loglik(logp: np.ndarray, spellings: list[list[int]], blank: int) -> float | None:
    vals = [v for v in (path_score(logp, t, blank) for t in spellings if t) if v is not None]
    return max(vals) if vals else None
