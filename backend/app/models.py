"""SQLAlchemy ORM models."""

from __future__ import annotations

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite drops tzinfo on read; treat naive stored datetimes as UTC so comparisons work."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)


class Role(enum.StrEnum):
    teacher = "teacher"
    hm = "hm"
    meo = "meo"
    deo = "deo"
    admin = "admin"


class ScopeType(enum.StrEnum):
    classroom = "classroom"
    school = "school"
    mandal = "mandal"
    district = "district"
    all = "all"


class Lang(enum.StrEnum):
    te = "te"
    en = "en"


class Mode(enum.StrEnum):
    item_check = "item_check"
    word_list = "word_list"
    oral_reading = "oral_reading"


class PassageStatus(enum.StrEnum):
    seed = "seed"
    approved = "approved"
    custom = "custom"
    archived = "archived"


class AssessmentStatus(enum.StrEnum):
    draft = "draft"  # item_check waiting for teacher marks
    queued = "queued"
    aligning = "aligning"
    transcribing = "transcribing"
    scoring = "scoring"
    done = "done"
    failed = "failed"
    needs_rerecord = "needs_rerecord"


class WordMark(enum.StrEnum):
    read = "read"
    substituted = "substituted"
    mispronounced = "mispronounced"
    skipped = "skipped"
    not_reached = "not_reached"
    uncertain = "uncertain"


# --------------------------------------------------------------------------------------
# Organisation hierarchy
# --------------------------------------------------------------------------------------


class District(Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_te: Mapped[str] = mapped_column(String(120))

    mandals: Mapped[list[Mandal]] = relationship(back_populates="district")


class Mandal(Base):
    __tablename__ = "mandals"

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), index=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_te: Mapped[str] = mapped_column(String(120))

    district: Mapped[District] = relationship(back_populates="mandals")
    schools: Mapped[list[School]] = relationship(back_populates="mandal")


class School(Base):
    __tablename__ = "schools"

    id: Mapped[int] = mapped_column(primary_key=True)
    mandal_id: Mapped[int] = mapped_column(ForeignKey("mandals.id"), index=True)
    name_en: Mapped[str] = mapped_column(String(160))
    name_te: Mapped[str] = mapped_column(String(160))
    udise_code: Mapped[str | None] = mapped_column(String(20), nullable=True)

    mandal: Mapped[Mandal] = relationship(back_populates="schools")
    classrooms: Mapped[list[Classroom]] = relationship(back_populates="school")


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    grade: Mapped[int] = mapped_column(Integer)  # 1..5
    section: Mapped[str] = mapped_column(String(4), default="A")

    school: Mapped[School] = relationship(back_populates="classrooms")
    students: Mapped[list[Student]] = relationship(back_populates="classroom")

    @property
    def label(self) -> str:
        return f"Class {self.grade}-{self.section}"


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), index=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_te: Mapped[str] = mapped_column(String(120))
    gender: Mapped[str | None] = mapped_column(String(1), nullable=True)
    roll_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    udise_id: Mapped[str | None] = mapped_column(String(32), nullable=True)

    classroom: Mapped[Classroom] = relationship(back_populates="students")
    assessments: Mapped[list[Assessment]] = relationship(back_populates="student")


class User(Base):
    """Demo persona. Real authentication (OTP/SSO) can replace the login route later."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_te: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(16), index=True)
    scope_type: Mapped[str] = mapped_column(String(16))
    scope_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title_en: Mapped[str] = mapped_column(String(160), default="")
    title_te: Mapped[str] = mapped_column(String(160), default="")


class AssessmentCycle(Base):
    __tablename__ = "assessment_cycles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    starts_on: Mapped[datetime] = mapped_column(Date)
    ends_on: Mapped[datetime] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------------------


class Passage(Base):
    __tablename__ = "passages"
    __table_args__ = (Index("ix_passages_lang_level_status", "lang", "level", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    lang: Mapped[str] = mapped_column(String(2))
    level: Mapped[str] = mapped_column(String(16))
    # low | medium | high within the level (content/levels.yaml `difficulties`)
    difficulty: Mapped[str] = mapped_column(String(8), default="medium", server_default="medium")
    mode: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(160))
    text: Mapped[str] = mapped_column(Text)
    # Frozen tokenisation used for alignment & scoring. Never recomputed after save.
    tokens: Mapped[list] = mapped_column(JSON, default=list)
    items: Mapped[list] = mapped_column(JSON, default=list)
    sentences: Mapped[list] = mapped_column(JSON, default=list)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default=PassageStatus.seed.value)
    source: Mapped[str] = mapped_column(String(200), default="")
    topic: Mapped[str] = mapped_column(String(120), default="")
    grade_hint: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rules_version: Mapped[str] = mapped_column(String(32), default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# --------------------------------------------------------------------------------------
# Assessments
# --------------------------------------------------------------------------------------


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (Index("ix_assessments_student_cycle", "student_id", "cycle_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    passage_id: Mapped[int] = mapped_column(ForeignKey("passages.id"), index=True)
    cycle_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_cycles.id"), nullable=True)
    lang: Mapped[str] = mapped_column(String(2))
    level_attempted: Mapped[str] = mapped_column(String(16))
    mode: Mapped[str] = mapped_column(String(16))
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    research_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default=AssessmentStatus.queued.value)
    progress: Mapped[str] = mapped_column(String(64), default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    audio_duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    audio_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    parent_assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessments.id"), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    student: Mapped[Student] = relationship(back_populates="assessments")
    passage: Mapped[Passage] = relationship()
    cycle: Mapped[AssessmentCycle | None] = relationship()
    words: Mapped[list[WordResult]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", order_by="WordResult.index"
    )
    result: Mapped[AssessmentResult | None] = relationship(
        back_populates="assessment", uselist=False, cascade="all, delete-orphan"
    )


class WordResult(Base):
    __tablename__ = "word_results"
    __table_args__ = (UniqueConstraint("assessment_id", "index", name="uq_word_results_idx"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    expected: Mapped[str] = mapped_column(String(120))
    heard: Mapped[str | None] = mapped_column(String(120), nullable=True)
    mark: Mapped[str] = mapped_column(String(16))
    start_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(8), default="model")  # model | teacher
    detail: Mapped[dict] = mapped_column(JSON, default=dict)

    assessment: Mapped[Assessment] = relationship(back_populates="words")


class AssessmentResult(Base):
    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), unique=True)
    words_total: Mapped[int] = mapped_column(Integer, default=0)
    words_attempted: Mapped[int] = mapped_column(Integer, default=0)
    words_correct: Mapped[int] = mapped_column(Integer, default=0)
    wcpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    level: Mapped[str] = mapped_column(String(16))
    suggestion: Mapped[str | None] = mapped_column(String(8), nullable=True)  # up | down
    teacher_override_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    tarl_group: Mapped[str] = mapped_column(String(16))
    activity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    patterns: Mapped[list] = mapped_column(JSON, default=list)
    quality: Mapped[dict] = mapped_column(JSON, default=dict)
    provenance: Mapped[dict] = mapped_column(JSON, default=dict)
    latencies: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    assessment: Mapped[Assessment] = relationship(back_populates="result")

    @property
    def final_level(self) -> str:
        return self.teacher_override_level or self.level


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
