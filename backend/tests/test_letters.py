"""Spoken letter suggestions on the fake acoustic model."""

import numpy as np
from app.content.passages import freeze_passage
from app.scoring.letters import candidate_letters, score_letters
from app.speech.audio import AudioClip
from app.speech.fake import FakeSpeech
from app.speech.registry import SpeechRegistry


def _clip(seconds: float = 8.0) -> AudioClip:
    rng = np.random.default_rng(0)
    return AudioClip((rng.standard_normal(int(16000 * seconds)) * 0.05).astype(np.float32), 16000)


def _grid(content, slug):
    p = next(p for p in content.seed_passages(slug[:2]).passages if p.slug == slug)
    return freeze_passage(content, lang=slug[:2], level="letter", mode="item_check", items=p.items)


def _marks(content, slug, said, unclear=()):
    fz = _grid(content, slug)
    FakeSpeech.script = {"letters": said, "unclear": list(unclear)}
    try:
        out = score_letters(_clip(), fz.tokens, lang=slug[:2], content=content, registry=SpeechRegistry("fake"))
    finally:
        FakeSpeech.script = {}
    return out


def test_candidates_include_confusables(content):
    c = candidate_letters(["ట", "క"], "te", content)
    assert c[:2] == ["ట", "క"] and "త" in c and "ఠ" in c and "గ" in c


def test_skip_misread_and_stop(content):
    # grid: అ ఆ ఇ ఈ ఉ ఊ ఎ ఏ ఒ ఓ ; child: అ, ఇ (skips ఆ), ఉ (for ఈ), ఉ, stops
    out = _marks(content, "te-letter-achchulu-1", ["అ", "ఇ", "ఉ", "ఉ"])
    m = [w.mark for w in out.words]
    assert m[:5] == ["read", "skipped", "read", "mispronounced", "read"]
    assert out.words[3].heard == "ఉ"
    assert set(m[5:]) == {"not_reached"}


def test_unclear_letter_is_left_for_the_teacher(content):
    out = _marks(content, "te-letter-achchulu-1", ["అ", "ఆ"], unclear=["ఆ"])
    assert out.words[1].mark == "uncertain"


def test_english_letter_names_and_sounds(content):
    # grid a..j; the fake "hears" spoken forms: "a", "bee", "kuh" (c's sound)
    out = _marks(content, "en-letter-lower-1", ["a", "bee", "kuh"])
    assert [w.mark for w in out.words[:3]] == ["read", "read", "read"]
