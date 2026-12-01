from app.content.passages import freeze_passage


def test_ladder_and_modes(content):
    assert content.levels.ladder == ["beginner", "letter", "word", "sentence", "paragraph", "story"]
    assert content.levels.mode_for("letter") == "item_check"
    assert content.levels.mode_for("word") == "word_list"
    assert content.levels.mode_for("story") == "oral_reading"
    assert content.levels.next_up("paragraph") == "story"
    assert content.levels.next_down("letter") == "beginner"


def test_every_label_is_bilingual(content):
    for lvl in content.levels.levels.values():
        assert lvl.label.te and lvl.label.en
    assert set(content.levels.difficulties) == {"low", "medium", "high"}
    for d in content.levels.difficulties.values():
        assert d.label.te and d.label.en
    for g in content.tarl.groups.values():
        assert g.label.te and g.label.en
        for act in g.activities.values():
            assert act.steps.get("te") and act.steps.get("en")
    for cfg in content.patterns.values():
        for p in cfg.patterns:
            assert p.label.te and p.label.en and p.tip.te and p.tip.en


def test_all_seed_passages_pass_validator(content):
    failures = []
    for lang in ("te", "en"):
        for sp in content.seed_passages(lang).passages:
            fz = freeze_passage(content, lang=lang, level=sp.level, mode=sp.mode, text=sp.text, items=sp.items)
            if not fz.validation.ok:
                failures.append((sp.slug, fz.validation.violations, fz.validation.metrics))
            assert fz.mode == content.levels.mode_for(sp.level)
    assert not failures, failures


def test_every_level_has_each_difficulty(content):
    """The assess picker filters by difficulty inside a level; no level may come up empty."""
    missing = []
    for lang in ("te", "en"):
        have = {(sp.level, sp.difficulty) for sp in content.seed_passages(lang).passages}
        for level in content.levels.ladder:
            if level == "beginner":
                continue
            missing += [(lang, level, d) for d in ("low", "medium", "high") if (level, d) not in have]
    assert not missing, missing


def test_validator_rejects_off_level(content):
    story = next(p for p in content.seed_passages("te").passages if p.level == "story")
    fz = freeze_passage(content, lang="te", level="sentence", mode="oral_reading", text=story.text)
    assert not fz.validation.ok
    assert any("word_count" in v for v in fz.validation.violations)


def test_speech_profiles_reference_defined_providers(content):
    for name, prof in content.speech.profiles.items():
        for a in prof.aligner_names():
            assert a in content.speech.providers, name
        for p in prof.asr.values():
            assert p in content.speech.providers, name


def test_telugu_uses_indicconformer_for_asr_and_alignment(content):
    """Product decision: Telugu depends on IndicConformer only (no MMS/uroman, no SraVaani)."""
    for name, prof in content.speech.profiles.items():
        if name == "fake":
            continue
        al = content.speech.providers[prof.aligner_for("te")]
        assert "indicconformer" in str(al.extra().get("model", "")).lower(), name
        if "te" in prof.asr:
            asr = content.speech.providers[prof.asr["te"]]
            assert "indic" in str(asr.extra().get("model", "")).lower(), name
