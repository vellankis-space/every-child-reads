"""Typed loader for the YAML content directory (levels, protocol, TaRL rules, patterns, ...)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from ..config import get_settings
from ..text.similarity import VariantRules


class Labelled(BaseModel):
    te: str
    en: str

    def get(self, lang: str) -> str:
        return self.te if lang == "te" else self.en


class LevelDef(BaseModel):
    order: int
    mode: str | None = None
    color: str
    label: Labelled
    label_en_ladder: str
    description: Labelled


Difficulty = Literal["low", "medium", "high"]
DIFFICULTIES: tuple[str, ...] = ("low", "medium", "high")


class DifficultyDef(BaseModel):
    order: int
    label: Labelled


class PassCriteria(BaseModel):
    accuracy_min: float
    wcpm_min: float | None = None


class QualityThresholds(BaseModel):
    min_mean_gop: float = 0.18
    min_rms: float = 0.004
    min_read_seconds: float = 1.0


class ScoringThresholds(BaseModel):
    sim_read_min: float = 0.85
    sim_mispronounced_min: float = 0.55
    gop_read_min: float = 0.5
    gop_weak_max: float = 0.15
    gop_ratio: float = 0.8
    gop_ratio_read: float = 0.98
    gop_veto_max: float = 0.02
    min_gap_s: float = 0.15
    gap_voiced_min_s: float = 0.05
    tail_pause_s: float = 1.5
    hesitation_s: float = 3.0
    min_coverage: float = 0.8
    prefix_tail_tolerance: int = 2
    quality: QualityThresholds = Field(default_factory=QualityThresholds)


class LevelsConfig(BaseModel):
    version: str
    ladder: list[str]
    levels: dict[str, LevelDef]
    pass_criteria: dict[str, dict[str, PassCriteria]]
    grade_expectations: dict[int, str]
    # Difficulty *within* a level (passage choice only; scoring and pass criteria stay per level).
    difficulties: dict[str, DifficultyDef] = Field(default_factory=dict)
    scoring: ScoringThresholds = Field(default_factory=ScoringThresholds)

    def order(self, level: str) -> int:
        return self.levels[level].order

    def mode_for(self, level: str) -> str | None:
        return self.levels[level].mode

    def next_up(self, level: str) -> str | None:
        i = self.ladder.index(level)
        return self.ladder[i + 1] if i + 1 < len(self.ladder) else None

    def next_down(self, level: str) -> str | None:
        i = self.ladder.index(level)
        return self.ladder[i - 1] if i > 0 else None

    def highest(self, levels: list[str]) -> str:
        return max(levels, key=self.order) if levels else self.ladder[0]

    def criteria(self, lang: str, level: str) -> PassCriteria | None:
        return self.pass_criteria.get(lang, {}).get(level)

    def expected_for_grade(self, grade: int) -> str:
        return self.grade_expectations.get(grade, self.ladder[-1])

    def label(self, level: str, lang: str) -> str:
        d = self.levels[level]
        if lang == "en":
            return d.label.en
        return d.label.te


class ProtocolStep(BaseModel):
    suggest: str
    max_level: str | None = None
    min_level: str | None = None


class RecordingConfig(BaseModel):
    max_seconds: int = 60
    item_check_max_seconds: int = 90
    countdown_warning_at: int = 10


class ProtocolConfig(BaseModel):
    version: str
    start_level_by_grade: dict[int, str]
    start_from_history: bool = True
    on_pass: ProtocolStep
    on_fail: ProtocolStep
    fail_at_min_level: str = "beginner"
    max_readings_per_session: int = 3
    recording: RecordingConfig = Field(default_factory=RecordingConfig)


class PatternDef(BaseModel):
    id: str
    detector: str
    drill_key: str
    label: Labelled
    description: Labelled
    tip: Labelled
    data: dict[str, Any] = Field(default_factory=dict)


class PatternsConfig(BaseModel):
    version: str
    min_count: int = 2
    patterns: list[PatternDef]

    def by_id(self) -> dict[str, PatternDef]:
        return {p.id: p for p in self.patterns}


class ActivityDef(BaseModel):
    id: str
    title: Labelled
    minutes: int = 10
    steps: dict[str, list[str]]


class GroupDef(BaseModel):
    label: Labelled
    activities: dict[str, ActivityDef]


class SheetConfig(BaseModel):
    title: Labelled
    sections: dict[str, Labelled]
    parent_note: Labelled
    max_error_words: int = 10
    max_drill_items: int = 8


class TarlConfig(BaseModel):
    version: str
    groups: dict[str, GroupDef]
    sheet: SheetConfig
    drills: dict[str, dict[str, list[str]]]


class VariantsConfig(BaseModel):
    version: str
    rules: list[dict[str, str]] = Field(default_factory=list)


class LetterLangConfig(BaseModel):
    confusables: list[list[str]] = Field(default_factory=list)
    spoken: dict[str, list[str]] = Field(default_factory=dict)


class LettersConfig(BaseModel):
    version: str
    conf_min: float = 0.6
    switch_logprob: float = -2.0
    te: LetterLangConfig = Field(default_factory=LetterLangConfig)
    en: LetterLangConfig = Field(default_factory=LetterLangConfig)

    def lang(self, lang: str) -> LetterLangConfig:
        return self.te if lang == "te" else self.en


class SpeechProfile(BaseModel):
    aligner: str | dict[str, str]  # one provider, or one per language
    asr: dict[str, str] = Field(default_factory=dict)

    def aligner_for(self, lang: str) -> str:
        if isinstance(self.aligner, str):
            return self.aligner
        if lang in self.aligner:
            return self.aligner[lang]
        return next(iter(self.aligner.values()))

    def aligner_names(self) -> list[str]:
        return [self.aligner] if isinstance(self.aligner, str) else list(dict.fromkeys(self.aligner.values()))


class SpeechProviderDef(BaseModel):
    model_config = ConfigDict(extra="allow")
    kind: str

    def extra(self) -> dict[str, Any]:
        return dict(self.model_extra or {})


class SpeechConfig(BaseModel):
    version: str
    profiles: dict[str, SpeechProfile]
    providers: dict[str, SpeechProviderDef]


class SeedPassage(BaseModel):
    slug: str
    level: str
    mode: str
    title: str
    topic: str = ""
    grade_hint: int | None = None
    difficulty: Difficulty
    items: list[str] = Field(default_factory=list)
    text: str = ""


class PassagesFile(BaseModel):
    version: str
    lang: str
    source: str = ""
    passages: list[SeedPassage]


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


class ContentStore:
    """All YAML content, parsed and validated once."""

    def __init__(self, content_dir: Path):
        self.dir = content_dir
        self.levels = LevelsConfig(**_load_yaml(content_dir / "levels.yaml"))
        self.protocol = ProtocolConfig(**_load_yaml(content_dir / "protocol.yaml"))
        self.tarl = TarlConfig(**_load_yaml(content_dir / "tarl_rules.yaml"))
        self.patterns: dict[str, PatternsConfig] = {
            "te": PatternsConfig(**_load_yaml(content_dir / "patterns_te.yaml")),
            "en": PatternsConfig(**_load_yaml(content_dir / "patterns_en.yaml")),
        }
        self.variants_cfg = VariantsConfig(**_load_yaml(content_dir / "variants_te.yaml"))
        self.variants = VariantRules.from_list(self.variants_cfg.rules)
        self.variants_en_cfg = VariantsConfig(**_load_yaml(content_dir / "variants_en.yaml"))
        self.variants_en = VariantRules.from_list(self.variants_en_cfg.rules)
        self.validation_raw: dict = _load_yaml(content_dir / "passage_validation.yaml")
        self.speech = SpeechConfig(**_load_yaml(content_dir / "speech.yaml"))
        self.letters = LettersConfig(**_load_yaml(content_dir / "letters.yaml"))

    @property
    def validation_rules(self) -> dict:
        return {k: v for k, v in self.validation_raw.items() if k != "version"}

    @property
    def rules_version(self) -> str:
        return "+".join(
            [
                f"levels:{self.levels.version}",
                f"protocol:{self.protocol.version}",
                f"tarl:{self.tarl.version}",
                f"patterns:{self.patterns['te'].version}/{self.patterns['en'].version}",
                f"variants:{self.variants_cfg.version}/{self.variants_en_cfg.version}",
                f"validation:{self.validation_raw.get('version', '?')}",
                f"letters:{self.letters.version}",
            ]
        )

    def variants_for(self, lang: str) -> VariantRules:
        return self.variants if lang == "te" else self.variants_en

    def seed_passages(self, lang: str) -> PassagesFile:
        return PassagesFile(**_load_yaml(self.dir / "passages" / f"{lang}.yaml"))

    def level_colors(self) -> dict[str, str]:
        return {k: v.color for k, v in self.levels.levels.items()}


@lru_cache
def get_content() -> ContentStore:
    return ContentStore(get_settings().content_dir)


def reload_content() -> ContentStore:
    get_content.cache_clear()
    return get_content()
