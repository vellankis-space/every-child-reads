"""Regressions found in the 30 Nov 2026 QA pass (see QA_FIX_PLAN.md)."""

import numpy as np
from app.content.passages import freeze_passage
from app.scoring import score_reading
from app.scoring.pipeline import _unrecognised_reason, voiced_ratio
from app.speech.audio import AudioClip
from app.speech.fake import FakeSpeech
from app.speech.registry import SpeechRegistry
from app.text.similarity import word_similarity


def _clip(seconds: float = 20.0, amp: float = 0.05) -> AudioClip:
    rng = np.random.default_rng(0)
    return AudioClip((rng.standard_normal(int(16000 * seconds)) * amp).astype(np.float32), 16000)


def _kite(content):
    passage = next(p for p in content.seed_passages("en").passages if p.slug == "en-paragraph-kite-1")
    return freeze_passage(content, lang="en", level="paragraph", mode="oral_reading", text=passage.text)


def _score(content, fz, clip, *, lang="en", level="paragraph"):
    return score_reading(
        clip, fz.tokens, lang=lang, level=level, mode="oral_reading", content=content, registry=SpeechRegistry("fake")
    )


def test_geminate_lla_spellings_are_equivalent(content):
    # #2: recognisers write నీళ్లు for నీళ్ళు; that is not a reading error.
    assert word_similarity("నీళ్ళు", "నీళ్లు", "te", content.variants) == 1.0
    assert word_similarity("మళ్ళీ", "మళ్లీ", "te", content.variants) == 1.0


def test_unspoken_tail_is_not_reached_not_skipped_or_read(content):
    # #3: child stops after "goes up"; the tail-tolerance words get aligner noise only.
    fz = _kite(content)
    FakeSpeech.script = {
        "transcript": "ravi has a red kite he takes it to the field the wind is strong today the kite goes up",
        "scores": {20: 0.11, 21: 0.57},  # "and", "up." were never said
        "default_score": 0.95,
    }
    try:
        out = _score(content, fz, _clip())
    finally:
        FakeSpeech.script = {}
    assert out.status == "done"
    assert out.words[19].mark == "read"
    assert out.words[20].mark == "not_reached"
    assert out.words[21].mark == "not_reached"
    assert "skipped" not in {w.mark for w in out.words[20:]}


def test_substitution_is_marked_substituted_unless_aligner_is_very_sure(content):
    # #9: "field" read as "farm" must count as an error unless the acoustics clearly say "field".
    fz = _kite(content)
    text = "ravi has a red kite he takes it to the farm the wind is strong today"
    FakeSpeech.script = {"transcript": text, "gop": {"field": 0.3}}
    try:
        out = _score(content, fz, _clip())
        assert out.words[10].mark == "substituted"
        assert out.words[10].heard == "farm"
        # "field" explains the audio as well as "farm" does -> don't accuse, flag it
        FakeSpeech.script = {"transcript": text, "gop": {"field": 0.9}}
        out = _score(content, fz, _clip())
        assert out.words[10].mark == "uncertain"
    finally:
        FakeSpeech.script = {}


def test_stopping_early_does_not_pass(content):
    # #10: 19 of 43 words read perfectly, then stopped well before the time limit.
    fz = _kite(content)
    FakeSpeech.script = {
        "transcript": "ravi has a red kite he takes it to the field the wind is strong today the kite goes up",
        "default_score": 0.95,
    }
    try:
        out = _score(content, fz, _clip(10.0))
        assert out.outcome is not None
        assert out.outcome.accuracy == 1.0
        assert out.outcome.coverage is not None and out.outcome.coverage < 0.8
        assert out.outcome.passed is False
        # The same partial read passes the coverage rule when the 60 s timer ran out.
        out = _score(content, fz, _clip(60.0))
        assert out.outcome is not None and out.outcome.coverage < 0.8
        assert out.quality["coverage"] == out.outcome.coverage
    finally:
        FakeSpeech.script = {}


def test_full_read_still_passes(content):
    fz = _kite(content)
    FakeSpeech.script = {"transcript": " ".join(t.norm for t in fz.tokens), "default_score": 0.95}
    try:
        out = _score(content, fz, _clip(20.0))
    finally:
        FakeSpeech.script = {}
    assert out.outcome is not None and out.outcome.passed is True
    assert out.outcome.coverage == 1.0


def test_unrecognised_reasons(content):
    # #16: tell the teacher *why* nothing matched.
    assert _unrecognised_reason("Do " * 40, 0.5) == "unclear_audio"
    assert _unrecognised_reason("are you talking to me", 0.6) == "nothing_recognised"
    assert _unrecognised_reason("anything", 0.03) == "silence"
    assert voiced_ratio(AudioClip(np.zeros(16000, dtype=np.float32), 16000)) == 0.0
    assert voiced_ratio(_clip(1.0, amp=0.1)) > 0.9


def test_nothing_recognised_keeps_diagnostics(content):
    fz = _kite(content)
    FakeSpeech.script = {"transcript": " ".join(["do"] * 30), "default_score": 0.3}
    try:
        out = _score(content, fz, _clip(10.0, amp=0.1))
    finally:
        FakeSpeech.script = {}
    assert out.status == "needs_rerecord"
    assert out.reason == "unclear_audio"
    assert out.quality["hyp_excerpt"].startswith("do do")
    assert out.quality["voiced_ratio"] > 0.5
