"""Pure-numpy CTC algorithms (no models needed)."""

import numpy as np
from app.speech.ctc import WordUnits, candidate_logliks, encode_pieces, forced_align, gop, softmax

BLANK = 0
V = 6  # 0 blank, 1..5 tokens


def _emissions(frames: list[int | None], hi: float = 0.9) -> np.ndarray:
    """One row per frame: the given token is likely (None = silence -> blank likely)."""
    lo = (1 - hi) / (V - 1)
    out = np.full((len(frames), V), lo)
    for t, tok in enumerate(frames):
        out[t, BLANK if tok is None else tok] = hi
    return np.log(out)


def test_word_spans_cover_the_word_not_just_peaks_and_never_overlap():
    # word A = tokens 1,2 spoken over frames 2-7; silence 8-11; word B = token 3 over 12-15
    frames = [None, None, 1, 1, 1, 2, 2, 2, None, None, None, None, 3, 3, 3, 3, None, None]
    spans = forced_align(_emissions(frames), [WordUnits([1, 2]), WordUnits([3])], BLANK, pad_frames=10)
    a, b = spans
    assert a is not None and b is not None
    assert a.core_start == 2 and a.core_end == 8
    assert b.core_start == 12 and b.core_end == 16
    assert a.end <= b.start  # padding splits the silence, no overlap
    assert a.end == 10 and b.start == 10  # midpoint of the 4-frame gap
    assert a.start == 0  # leading silence goes to the first word (capped by pad_frames)


def test_penalised_star_absorbs_a_repetition_instead_of_stretching_the_word():
    # "3 ... 1 2" where reference is just word [1,2]: the leading 3s are garbage
    frames = [3, 3, 3, 3, None, 1, 1, 2, 2, None]
    (span,) = forced_align(_emissions(frames), [WordUnits([1, 2])], BLANK)
    assert span is not None
    assert span.core_start == 5 and span.core_end == 9


def test_words_without_tokens_are_skipped_and_short_audio_raises():
    spans = forced_align(_emissions([1, 1, None]), [WordUnits([]), WordUnits([1])], BLANK)
    assert spans[0] is None and spans[1] is not None
    try:
        forced_align(_emissions([1]), [WordUnits([1, 2, 3])], BLANK, star_edges=False)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_gop_separates_the_right_word_from_a_substitution():
    lp = _emissions([None, 1, 1, 2, 2, None])
    assert gop(lp, [1, 2], BLANK) > 0.8
    assert gop(lp, [4, 5], BLANK) < 0.2


def test_candidate_scoring_picks_the_spoken_letter():
    lp = _emissions([None, 3, 3, None])
    post = softmax(candidate_logliks(lp, [[1], [3], [4]], BLANK))
    assert int(np.argmax(post)) == 1 and post[1] > 0.9


def test_encode_pieces_prefers_fewest_pieces_and_drops_unknown_chars():
    vocab = {"▁": 0, "▁ka": 1, "k": 2, "a": 3, "ka": 4, "t": 5, "▁t": 6}
    assert encode_pieces("kat", vocab) == [1, 5]
    assert encode_pieces("t?a", vocab) == [6, 3]


def test_decode_loop_reads_a_sequence_of_letters_with_silence_and_noise():
    from app.speech.ctc import decode_loop

    # tokens: 1="ka", 2="ga", 3="ta"; 5 = something outside the candidate set
    frames = [None, 1, 1, None, None, 2, 2, None, 5, 5, 5, None, 3, None]
    segs = decode_loop(_emissions(frames), [[1], [2], [3]], BLANK)
    assert [c for c, _, _ in segs] == [0, 1, 2]
    assert segs[0][1] == 1 and segs[2][1] == 12


def test_decode_loop_splits_a_repeated_letter():
    from app.speech.ctc import decode_loop

    frames = [None, 1, 1, None, 1, 1, None]
    segs = decode_loop(_emissions(frames), [[1], [2]], BLANK)
    assert [c for c, _, _ in segs] == [0, 0]
