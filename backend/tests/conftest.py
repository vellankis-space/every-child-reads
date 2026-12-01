"""Test fixtures: isolated SQLite DB, fake speech profile, seeded minimal hierarchy."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="ecr-test-"))
os.environ.setdefault("ECR_DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("ECR_DATA_DIR", str(_TMP))
os.environ.setdefault("ECR_AUDIO_DIR", str(_TMP / "audio"))
os.environ.setdefault("ECR_SPEECH_PROFILE", "fake")
os.environ.setdefault("ECR_DEMO_PIN", "1234")
# The test client speaks plain HTTP; a Secure cookie from a demo-machine .env would be dropped.
os.environ.setdefault("ECR_COOKIE_SECURE", "false")

from app.content import get_content  # noqa: E402
from app.content.passages import freeze_passage  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    AssessmentCycle,
    Classroom,
    District,
    Mandal,
    Passage,
    PassageStatus,
    School,
    Student,
    User,
)


@pytest.fixture(scope="session")
def content():
    return get_content()


@pytest.fixture()
def db() -> Iterator:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def seed_minimal(db, content) -> dict:
    d = District(name_te="జిల్లా", name_en="District")
    db.add(d)
    db.flush()
    m = Mandal(district_id=d.id, name_te="మండలం", name_en="Mandal")
    db.add(m)
    db.flush()
    s1 = School(mandal_id=m.id, name_te="బడి 1", name_en="School 1", udise_code="1")
    s2 = School(mandal_id=m.id, name_te="బడి 2", name_en="School 2", udise_code="2")
    db.add_all([s1, s2])
    db.flush()
    c1 = Classroom(school_id=s1.id, grade=3, section="A")
    c2 = Classroom(school_id=s2.id, grade=2, section="A")
    db.add_all([c1, c2])
    db.flush()
    st1 = Student(classroom_id=c1.id, name_te="రాము", name_en="Ramu", roll_no=1)
    st2 = Student(classroom_id=c2.id, name_te="సీత", name_en="Sita", roll_no=1)
    db.add_all([st1, st2])
    teacher = User(name_te="టీచర్", name_en="Teacher", role="teacher", scope_type="classroom", scope_id=c1.id)
    hm = User(name_te="HM", name_en="HM", role="hm", scope_type="school", scope_id=s1.id)
    deo = User(name_te="DEO", name_en="DEO", role="deo", scope_type="district", scope_id=d.id)
    db.add_all([teacher, hm, deo])
    cycle = AssessmentCycle(name="C1", starts_on=date(2026, 1, 1), ends_on=date(2026, 12, 31), is_current=True)
    db.add(cycle)
    passages: dict[str, Passage] = {}
    for lang in ("te", "en"):
        for sp in content.seed_passages(lang).passages:
            fz = freeze_passage(content, lang=lang, level=sp.level, mode=sp.mode, text=sp.text, items=sp.items)
            p = Passage(
                slug=sp.slug,
                lang=lang,
                level=sp.level,
                difficulty=sp.difficulty,
                mode=sp.mode,
                title=sp.title,
                text=fz.text,
                tokens=fz.tokens_json,
                items=fz.items,
                sentences=fz.sentences,
                metrics=fz.validation.metrics,
                status=PassageStatus.seed.value,
                rules_version=content.rules_version,
            )
            db.add(p)
            passages[sp.slug] = p
    db.commit()
    return {
        "district": d,
        "mandal": m,
        "schools": [s1, s2],
        "classrooms": [c1, c2],
        "students": [st1, st2],
        "teacher": teacher,
        "hm": hm,
        "deo": deo,
        "cycle": cycle,
        "passages": passages,
    }


@pytest.fixture()
def seeded(db, content) -> dict:
    return seed_minimal(db, content)


@pytest.fixture()
def client(seeded):
    from app import jobs
    from app.main import app
    from fastapi.testclient import TestClient

    # Each TestClient runs its own event loop; a queue left over from a previous client has
    # workers bound to a dead loop, so jobs would sit in "queued" forever.
    jobs._queue = None
    with TestClient(app) as c:
        c.post("/api/auth/pin", json={"pin": "1234"})
        yield c


def login(client, user_id: int) -> None:
    r = client.post(f"/api/auth/login/{user_id}")
    assert r.status_code == 200, r.text
