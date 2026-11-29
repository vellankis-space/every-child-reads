from app.text.akshara import analyse_word, segment_aksharas, telugu_metrics
from app.text.normalize import normalize_text, normalize_word
from app.text.similarity import VariantRules, word_similarity
from app.text.tokenize import sentence_spans, tokenize


def test_segment_simple_and_conjunct():
    assert segment_aksharas("కాకి") == ["కా", "కి"]
    assert segment_aksharas("అమ్మ") == ["అ", "మ్మ"]
    assert segment_aksharas("పక్షి") == ["ప", "క్షి"]
    assert segment_aksharas("పంట") == ["పం", "ట"]


def test_akshara_features():
    aks = analyse_word("అమ్మ")
    assert not aks[0].is_conjunct and aks[0].independent_vowel == "అ"
    assert aks[1].is_conjunct and aks[1].consonants == ["మ", "మ"]
    kaa = analyse_word("కా")[0]
    assert kaa.has_vowel_sign and kaa.is_long_vowel
    assert analyse_word("కి")[0].has_vowel_sign and not analyse_word("కి")[0].is_long_vowel


def test_metrics_counts_conjuncts():
    m = telugu_metrics(["అమ్మ", "నది"])
    assert m["akshara_count"] == 4
    assert 0 < m["conjunct_ratio"] <= 0.5


def test_normalize_word_strips_punct_and_zero_width():
    assert normalize_word("రాము.", "te") == "రాము"
    assert normalize_word("\u200cHello,", "en") == "hello"
    assert normalize_text("a   b\n c") == "a b c"


def test_tokenize_and_sentences_te():
    toks = tokenize("రాము బడికి వెళ్ళాడు. సీత పాట పాడింది.", "te")
    assert [t.norm for t in toks] == ["రాము", "బడికి", "వెళ్ళాడు", "సీత", "పాట", "పాడింది"]
    assert sentence_spans(toks) == [[0, 2], [3, 5]]
    assert toks[2].units == ["వె", "ళ్ళా", "డు"]


def test_similarity_variants_make_equivalents_identical():
    rules = VariantRules.from_list([{"pattern": "[ఙఞణనమ]్(?=[క-భ])", "replace": "ం"}])
    assert word_similarity("పంట", "పణ్ట", "te", rules) == 1.0
    assert word_similarity("పంట", "పణ్ట", "te") < 1.0
    assert word_similarity("cat", "cat", "en") == 1.0
    assert 0.3 < word_similarity("కాకి", "కాకీ", "te") < 1.0
    assert word_similarity("కాకి", "పులి", "te") < 0.55
