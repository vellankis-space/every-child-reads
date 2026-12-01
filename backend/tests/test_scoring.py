import numpy as np
from app.content.passages import freeze_passage
from app.diagnosis import detect_patterns
from app.scoring import score_item_check, score_reading
from app.scoring.merge import ScoredWord
from app.scoring.prefix import align_hypothesis
from app.speech.audio import AudioClip
from app.speech.base import TranscriptWord
from app.speech.fake import FakeSpeech
from app.speech.registry import SpeechRegistry


def _clip(seconds: float = 20.0) -> AudioClip:
    rng = np.random.default_rng(0)
    return AudioClip((rng.standard_normal(int(16000 * seconds)) * 0.05).astype(np.float32), 16000)


def _hyp(text: str) -> list[TranscriptWord]:
    return [TranscriptWord(w, i * 0.4, i * 0.4 + 0.35) for i, w in enumerate(text.split())]


def test_prefix_detection_partial_read(content):
    ref = ["ravi", "has", "a", "red", "kite", "he", "takes", "it", "to", "the", "field"]
    pa = align_hypothesis(ref, _hyp("ravi has a red kite he takes"), "en", variants=None, match_threshold=0.55)
    assert pa.last_matched == 6
    assert pa.last_reached == 8  # + tail tolerance 2
    assert pa.pairs[0].sim == 1.0


def test_prefix_detection_substitution_and_skip(content):
    ref = ["the", "cat", "is", "black"]
    pa = align_hypothesis(ref, _hyp("the dog black"), "en", variants=None, match_threshold=0.55)
    assert 2 not in pa.pairs or pa.pairs[2].sim < 0.55  # "is" skipped or paired as substitution
    assert pa.pairs[3].sim == 1.0
    assert pa.pairs[1].text == "dog"


def test_score_reading_marks_not_reached_and_substituted(content):
    passage = next(p for p in content.seed_passages("en").passages if p.slug == "en-paragraph-kite-1")
    fz = freeze_passage(content, lang="en", level="paragraph", mode="oral_reading", text=passage.text)
    FakeSpeech.script = {"transcript": "ravi has a red kite he takes it to the park", "default_score": 0.8}
    reg = SpeechRegistry("fake")
    out = score_reading(
        _clip(), fz.tokens, lang="en", level="paragraph", mode="oral_reading", content=content, registry=reg
    )
    assert out.status == "done"
    marks = [w.mark for w in out.words]
    assert marks[0] == "read"
    assert "not_reached" in marks
    assert marks[10] in {"substituted", "uncertain"}  # field -> park (index 9 is "the")
    assert out.words[10].heard == "park"
    assert out.outcome is not None and out.outcome.words_attempted >= 9
    assert out.outcome.wcpm is not None
    FakeSpeech.script = {}


def test_score_reading_aligner_only_never_says_skipped(content):
    passage = next(p for p in content.seed_passages("te").passages if p.slug == "te-sentence-badi-1")
    fz = freeze_passage(content, lang="te", level="sentence", mode="oral_reading", text=passage.text)
    FakeSpeech.script = {"scores": {1: 0.05, 2: 0.1}, "default_score": 0.9}
    reg = SpeechRegistry("fake")
    reg.asr_enabled = False  # aligner-only path, with the fake aligner (no torch needed)
    out = score_reading(
        _clip(), fz.tokens, lang="te", level="sentence", mode="oral_reading", content=content, registry=reg
    )
    assert out.status == "done"
    assert "skipped" not in {w.mark for w in out.words}
    assert out.words[1].mark == "uncertain"
    FakeSpeech.script = {}


def test_silence_is_rerecord(content):
    passage = next(p for p in content.seed_passages("te").passages if p.slug == "te-sentence-badi-1")
    fz = freeze_passage(content, lang="te", level="sentence", mode="oral_reading", text=passage.text)
    quiet = AudioClip(np.zeros(16000 * 5, dtype=np.float32), 16000)
    out = score_reading(
        quiet,
        fz.tokens,
        lang="te",
        level="sentence",
        mode="oral_reading",
        content=content,
        registry=SpeechRegistry("fake"),
    )
    assert out.status == "needs_rerecord" and out.reason == "silence"


def test_item_check_outcome(content):
    passage = next(p for p in content.seed_passages("te").passages if p.level == "letter")
    fz = freeze_passage(content, lang="te", level="letter", mode="item_check", items=passage.items)
    marks = ["correct"] * 9 + ["incorrect"]
    out = score_item_check(fz.tokens, marks, lang="te", level="letter", content=content)
    assert out.outcome.passed and out.outcome.level == "letter" and out.outcome.suggestion == "up"
    out2 = score_item_check(fz.tokens, ["incorrect"] * 10, lang="te", level="letter", content=content)
    assert not out2.outcome.passed and out2.outcome.level == "beginner"


def test_patterns_detect_vattu_and_dirgha(content):
    words = [
        ScoredWord(0, "అమ్మ", "అమ", "mispronounced", None, None, 0.3),
        ScoredWord(1, "పిల్లి", "పిలి", "mispronounced", None, None, 0.3),
        ScoredWord(2, "కాకి", "కాకీ", "mispronounced", None, None, 0.3),
        ScoredWord(3, "పులి", "పూలి", "mispronounced", None, None, 0.3),
    ]
    found = {p["id"]: p["count"] for p in detect_patterns(words, "te", content)}
    assert found.get("vattulu") == 2
    assert found.get("dirgha_hrasva") == 2


def test_patterns_english(content):
    words = [
        ScoredWord(0, "stop", "top", "substituted", None, None, 0.2),
        ScoredWord(1, "blue", "bue", "substituted", None, None, 0.2),
        ScoredWord(2, "said", "sed", "substituted", None, None, 0.2),
        ScoredWord(3, "was", "vas", "substituted", None, None, 0.2),
    ]
    found = {p["id"]: p["count"] for p in detect_patterns(words, "en", content)}
    assert found.get("blends") == 2
    assert found.get("sight_words") == 2


def test_snippet_never_reaches_into_a_neighbouring_word():
    from app.scoring.clips import snippet_bounds

    timed = [(0, 1.00, 1.30), (1, 1.32, 1.60), (2, 2.50, 2.90), (3, None, None)]
    # tight neighbours: clamp at the midpoints (1.31) instead of a 0.25 s pad into "0" and "2"
    lo, hi = snippet_bounds(timed, 1, 10.0)
    assert 1.30 <= lo <= 1.32 and hi <= 1.72
    # isolated word: small margin before, a little more after
    assert snippet_bounds(timed, 2, 10.0) == (2.44, 3.02)
    assert snippet_bounds(timed, 3, 10.0) is None
    assert snippet_bounds(timed, 0, 10.0)[0] == 0.94


def test_item_check_skips_count_and_few_answers_do_not_pass(content):
    """Letter-check loophole: '-' (skipped) used to become not_reached, so 2/10 answered = 100%."""
    passage = next(p for p in content.seed_passages("te").passages if p.level == "letter")
    fz = freeze_passage(content, lang="te", level="letter", mode="item_check", items=passage.items)
    out = score_item_check(fz.tokens, ["correct"] * 2 + ["skipped"] * 8, lang="te", level="letter", content=content)
    assert [w.mark for w in out.words[2:]] == ["skipped"] * 8
    assert out.outcome.accuracy == 0.2 and not out.outcome.passed
    out = score_item_check(fz.tokens, ["correct"] * 2 + ["unmarked"] * 8, lang="te", level="letter", content=content)
    assert out.outcome.accuracy == 1.0 and out.outcome.coverage == 0.2 and not out.outcome.passed
    out = score_item_check(fz.tokens, ["correct"] * 9 + ["unmarked"], lang="te", level="letter", content=content)
    assert out.outcome.passed
