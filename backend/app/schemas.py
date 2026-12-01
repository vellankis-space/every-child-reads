"""Request bodies (pydantic). Responses are built by ``serializers.py``."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class PinIn(BaseModel):
    pin: str = Field(min_length=1, max_length=32)


class PassageIn(BaseModel):
    lang: str = Field(pattern="^(te|en)$")
    level: str
    mode: str = Field(pattern="^(item_check|word_list|oral_reading)$")
    title: str = Field(min_length=1, max_length=160)
    text: str = ""
    items: list[str] = Field(default_factory=list)
    topic: str = ""
    grade_hint: int | None = None
    difficulty: str = Field(default="medium", pattern="^(low|medium|high)$")
    status: str = "custom"
    force: bool = False  # save even when the validator reports violations

    @field_validator("items")
    @classmethod
    def _clean_items(cls, v: list[str]) -> list[str]:
        return [i.strip() for i in v if i and i.strip()]


class PassageValidateIn(BaseModel):
    lang: str = Field(pattern="^(te|en)$")
    level: str
    mode: str
    text: str = ""
    items: list[str] = Field(default_factory=list)


class ItemMarksIn(BaseModel):
    marks: list[str]

    @field_validator("marks")
    @classmethod
    def _valid(cls, v: list[str]) -> list[str]:
        allowed = {"correct", "incorrect", "skipped", "unmarked"}
        bad = [m for m in v if m not in allowed]
        if bad:
            raise ValueError(f"invalid marks: {bad[:3]}")
        return v


class OverrideIn(BaseModel):
    level: str
    reason: str = Field(default="", max_length=500)


class CycleIn(BaseModel):
    name: str
    starts_on: str
    ends_on: str
    is_current: bool = False
