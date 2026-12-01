"""Scoring rules for the edge cases teachers meet, in both languages (fake acoustic model).

Each test scripts what the recogniser heard (with word times) and how well each expected word
fits its audio (GOP), then checks the mark the teacher would see.
"""

from __future__ import annotations

import numpy as np
import pytest
from app.content.passages import freeze_passage
from app.scoring import score_reading
from app.speech.audio import AudioClip
from app.speech.fake import FakeSpeech
from app.speech.registry import SpeechRegistry


def _clip(seconds: float = 12.0) -> AudioClip:
    rng = np.random.default_rng(0)
    return AudioClip((rng.standard_normal(int(16000 * seconds)) * 0.05).astype(np.float32), 16000)


def _times(n: int, start: float = 0.5, step: float = 0.5, gaps: dict[int, float] | None = None) -> list[list[float]]:
    out, t = [], start
    for i in range(n):
        t += (gaps or {}).get(i, 0.0)
        out.append([round(t, 3), round(t + step - 0.05, 3)])
        t += step
    return out


def _score(content, lang: str, text: str, heard: str, *, gaps=None, gop=None, seconds=12.0, level="paragraph"):
    fz = freeze_passage(content, lang=lang, level=level, mode="oral_reading", text=text)
    words = heard.split()
    FakeSpeech.script = {"transcript": heard, "times": _times(len(words), gaps=gaps), "gop": gop or {}}
    try:
        out = score_reading(
            _clip(seconds),
            fz.tokens,
            lang=lang,
            level=level,
            mode="oral_reading",
            content=content,
            registry=SpeechRegistry("fake"),
        )
    finally:
        FakeSpeech.script = {}
    return out


def marks(out) -> list[str]:
    return [w.mark for w in out.words]


EN = "The cat is black. It sits on a mat. I like my cat."
TE = "రాము బడికి వెళ్ళాడు. సీత పాట పాడింది. కాకి చెట్టు మీద ఉంది."


@pytest.mark.parametrize(("lang", "text"), [("en", EN), ("te", TE)])
def test_clean_read_is_all_read(content, lang, text):
    out = _score(content, lang, text, " ".join(text.replace(".", "").split()))
    assert set(marks(out)) == {"read"}
    assert out.outcome.accuracy == 1.0


def test_skipped_line_is_skipped_and_has_no_clip(content):
    # child jumps from "black." straight to "I like my cat." with no speech in between
    out = _score(content, "en", EN, "the cat is black i like my cat")
    m = marks(out)
    assert m[4:9] == ["skipped"] * 5  # It sits on a mat.
    assert all(out.words[i].start is None for i in range(4, 9))
    assert m[9:] == ["read"] * 4


def test_substitution_and_near_miss(content):
    out = _score(content, "en", EN, "the cat is block it sits on a rug i like my cat")
    assert out.words[3].mark == "mispronounced" and out.words[3].heard == "block"
    assert out.words[8].mark == "substituted" and out.words[8].heard == "rug"


def test_asr_spelling_drift_with_strong_acoustics_is_read(content):
    # ASR wrote "block" but "black" explains the audio as well as "block" does -> read
    out = _score(content, "en", EN, "the cat is block it sits on a mat i like my cat", gop={"black": 0.96})
    assert out.words[3].mark == "read"


def test_asr_autocorrect_is_vetoed_by_acoustics(content):
    # ASR "heard" mat but the audio doesn't support it at all (language-model correction)
    out = _score(content, "en", EN, "the cat is black it sits on a mat i like my cat", gop={"mat": 0.0})
    assert out.words[8].mark == "mispronounced" and out.words[8].detail.get("veto")


def test_self_correction_counts_final_attempt(content):
    out = _score(content, "en", EN, "the cut cat is black it sits on a mat i like my cat")
    assert out.words[1].mark == "read"
    assert "self_correction" in out.words[1].detail["events"]
    # correct first, then changed to a wrong word: the final attempt is scored
    out = _score(content, "en", EN, "the cat cut is black it sits on a mat i like my cat")
    assert out.words[1].mark == "mispronounced"


def test_repetition_and_insertion_are_not_errors(content):
    out = _score(content, "en", EN, "the cat cat is black it sits on a big mat i like my cat")
    assert set(marks(out)) == {"read"}
    assert "repetition" in out.words[1].detail["events"]
    assert "insertion" in out.words[8].detail["events"]
    assert out.quality["events"] == {"repetition": 1, "insertion": 1}


def test_stopping_then_talking_is_not_reached_not_substituted(content):
    # reads up to "mat." then, after a pause, the teacher says "okay good stop"
    heard = "the cat is black it sits on a mat okay good stop"
    out = _score(content, "en", EN, heard, gaps={9: 2.5})
    m = marks(out)
    assert m[:9] == ["read"] * 9
    assert "substituted" not in m[9:]
    assert out.quality.get("chatter_words") == 3


def test_word_the_asr_dropped_but_audio_has_is_read(content):
    # "is" missing from the transcript, but there is speech where it belongs and it fits
    out = _score(content, "en", EN, "the cat black it sits on a mat i like my cat", gaps={2: 0.4}, gop={"is": 0.9})
    assert out.words[2].mark == "read" and out.words[2].start is not None


def test_speech_that_is_not_the_word_is_left_for_the_teacher(content):
    out = _score(content, "en", EN, "the cat black it sits on a mat i like my cat", gaps={2: 0.4}, gop={"is": 0.05})
    assert out.words[2].mark == "uncertain"


def test_numbers_contractions_and_hyphens(content):
    text = "It's 5 o'clock. I have 12 ice-cream cones."
    out = _score(content, "en", text, "it is five o'clock i have twelve ice cream cones")
    assert set(marks(out)) == {"read"}


def test_telugu_vowel_sandhi_join(content):
    text = "అక్కడ ఒక కాకి ఉంది. అది నీళ్ళు తాగింది."
    out = _score(content, "te", text, "అక్కడొక కాకి ఉంది అది నీళ్లు తాగింది")
    assert set(marks(out)) == {"read"}


def test_telugu_word_final_vowel_length_is_not_an_error(content):
    out = _score(content, "te", TE, "రాము బడికి వెళ్ళాడు సీత పాట పాడింది కాకీ చెట్టు మీద ఉందీ")
    assert set(marks(out)) == {"read"}


def test_telugu_retroflex_dental_and_vowel_length_inside_a_word_are_errors(content):
    out = _score(content, "te", TE, "రాము బడికి వెళ్ళడు సీత పాట పాడింది తాకి చెత్తు మీద ఉంది")
    assert out.words[2].mark == "mispronounced"  # వెళ్ళాడు -> వెళ్ళడు (vowel length)
    assert out.words[6].mark == "mispronounced"  # కాకి -> తాకి
    assert out.words[7].mark == "mispronounced"  # చెట్టు -> చెత్తు (retroflex -> dental)


def test_long_pause_is_a_hesitation_event(content):
    out = _score(content, "en", EN, "the cat is black it sits on a mat i like my cat", gaps={4: 4.0})
    assert out.words[4].mark == "read"
    assert "hesitation" in out.words[4].detail["events"]


def test_alignment_failure_never_claims_skipped(content, monkeypatch):
    def boom(self, audio, sr):
        raise RuntimeError("aligner down")

    monkeypatch.setattr(FakeSpeech, "analyse", boom)
    out = _score(content, "en", EN, "the cat black it sits on a mat i like my cat")
    assert out.status == "done"
    assert out.words[2].mark == "uncertain"
    assert "skipped" not in marks(out)


def test_looping_transcript_falls_back_to_the_aligner(content):
    fz = freeze_passage(content, lang="en", level="sentence", mode="oral_reading", text=EN)
    FakeSpeech.script = {"transcript": " ".join(["do"] * 30), "default_score": 0.9, "scores": {}}
    try:
        out = score_reading(
            _clip(),
            fz.tokens,
            lang="en",
            level="sentence",
            mode="oral_reading",
            content=content,
            registry=SpeechRegistry("fake"),
        )
    finally:
        FakeSpeech.script = {}
    assert out.status == "done" and out.quality["asr_degenerate"] is True
    assert "skipped" not in marks(out)
