"""Rule-based passage level validator.

Thresholds live in ``content/passage_validation.yaml``. A rule whose value is a two-element
list is a closed range on the metric of the same name; keys ending in ``_max`` / ``_min``
bound the metric named by the prefix. Unknown metrics are reported as warnings, never
violations, so new rules can be introduced gradually.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .akshara import telugu_metrics
from .tokenize import Token, sentence_spans


@dataclass
class ValidationResult:
    ok: bool
    metrics: dict
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _fk_grade(text: str) -> float | None:
    try:
        import textstat

        return round(float(textstat.flesch_kincaid_grade(text)), 2)
    except Exception:  # pragma: no cover - optional metric
        return None


def passage_metrics(tokens: list[Token], lang: str, mode: str, text: str = "") -> dict:
    words = [t.norm for t in tokens]
    is_text = mode == "oral_reading"
    m: dict = {
        "word_count": len(words),
        "item_count": len(words),
        "unique_words": len(set(words)),
        "sentence_count": len(sentence_spans(tokens)) if is_text else len(words),
        "max_units_per_item": max((len(t.units) for t in tokens), default=0),
    }
    if lang == "te":
        m.update(telugu_metrics(words))
        m["avg_word_len"] = m["avg_aksharas_per_word"]
    else:
        lengths = [len(w) for w in words] or [0]
        m["avg_word_len"] = round(sum(lengths) / len(lengths), 2)
        m["max_word_len"] = max(lengths)
        m["long_word_ratio"] = round(sum(1 for n in lengths if n > 6) / max(len(lengths), 1), 3)
        m["fk_grade"] = _fk_grade(text) if is_text and text else None
    return m


def validate_passage(
    tokens: list[Token], lang: str, level: str, mode: str, rules: dict, text: str = ""
) -> ValidationResult:
    metrics = passage_metrics(tokens, lang, mode, text)
    spec = (rules.get(lang) or {}).get(level)
    if spec is None:
        return ValidationResult(True, metrics, warnings=[f"no validation rules for {lang}/{level}"])

    violations: list[str] = []
    warnings: list[str] = []
    expected_mode = spec.get("mode")
    if expected_mode and expected_mode != mode:
        violations.append(f"mode must be {expected_mode} for level {level} (got {mode})")

    for key, bound in spec.items():
        if key == "mode":
            continue
        if isinstance(bound, list) and len(bound) == 2:
            metric, lo, hi = key, bound[0], bound[1]
            value = metrics.get(metric)
            if value is None:
                warnings.append(f"metric {metric} unavailable")
            elif not (lo <= value <= hi):
                violations.append(f"{metric}={value} outside [{lo}, {hi}]")
        elif key.endswith("_max"):
            metric = key[:-4]
            value = metrics.get(metric)
            if value is None:
                warnings.append(f"metric {metric} unavailable")
            elif value > bound:
                violations.append(f"{metric}={value} above max {bound}")
        elif key.endswith("_min"):
            metric = key[:-4]
            value = metrics.get(metric)
            if value is None:
                warnings.append(f"metric {metric} unavailable")
            elif value < bound:
                violations.append(f"{metric}={value} below min {bound}")
        else:
            warnings.append(f"unknown rule {key}")

    if not tokens:
        violations.append("passage has no words")
    return ValidationResult(not violations, metrics, violations, warnings)
