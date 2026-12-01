"""Seed the SQLite database with the demo hierarchy, personas, passages and two synthetic cycles.

Usage (from repo root):
    cd backend && uv run python ../scripts/seed_demo.py [--reset] [--no-results]

Everything created here is synthetic DEMO data. Passages come from content/passages/*.yaml and
are validated + tokenised (frozen) exactly as the Add-Passage form would do.
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.content import get_content  # noqa: E402
from app.content.passages import freeze_passage  # noqa: E402
from app.db import Base, SessionLocal, engine, init_db  # noqa: E402
from app.models import (  # noqa: E402
    Assessment,
    AssessmentCycle,
    AssessmentResult,
    AssessmentStatus,
    Classroom,
    District,
    Mandal,
    Passage,
    PassageStatus,
    School,
    Student,
    User,
    WordResult,
)

rng = random.Random(2026)

GIRL_NAMES = [
    ("లక్ష్మి", "Lakshmi"),
    ("సరస్వతి", "Saraswati"),
    ("అనూష", "Anusha"),
    ("దివ్య", "Divya"),
    ("శ్రావణి", "Sravani"),
    ("హరిణి", "Harini"),
    ("మౌనిక", "Mounika"),
    ("స్వాతి", "Swathi"),
    ("భవాని", "Bhavani"),
    ("కావ్య", "Kavya"),
    ("నందిని", "Nandini"),
    ("ప్రియ", "Priya"),
    ("మేఘన", "Meghana"),
    ("సంధ్య", "Sandhya"),
    ("వర్ష", "Varsha"),
    ("అఖిల", "Akhila"),
]
BOY_NAMES = [
    ("రాము", "Ramu"),
    ("రవి", "Ravi"),
    ("కిరణ్", "Kiran"),
    ("సాయి", "Sai"),
    ("అర్జున్", "Arjun"),
    ("వంశీ", "Vamshi"),
    ("నవీన్", "Naveen"),
    ("హరీష్", "Harish"),
    ("మహేష్", "Mahesh"),
    ("చరణ్", "Charan"),
    ("తేజ", "Teja"),
    ("అనిల్", "Anil"),
    ("కార్తీక్", "Karthik"),
    ("మణి", "Mani"),
    ("శివ", "Shiva"),
    ("యశ్వంత్", "Yashwanth"),
]
SURNAMES = [
    ("రెడ్డి", "Reddy"),
    ("గౌడ్", "Goud"),
    ("నాయక్", "Naik"),
    ("యాదవ్", "Yadav"),
    ("రావు", "Rao"),
    ("కుమార్", "Kumar"),
    ("బాబు", "Babu"),
    ("మాదిగ", "Madiga"),
    ("ముదిరాజ్", "Mudiraj"),
]

HIERARCHY = {
    "district": ("మేడ్చల్-మల్కాజిగిరి", "Medchal-Malkajgiri"),
    "mandals": [
        {
            "name": ("షామీర్‌పేట", "Shamirpet"),
            "schools": [
                ("ZPHS షామీర్‌పేట", "ZPHS Shamirpet", "36100100101"),
                ("MPPS అలియాబాద్", "MPPS Aliabad", "36100100203"),
            ],
        },
        {
            "name": ("కీసర", "Keesara"),
            "schools": [
                ("MPUPS కీసర", "MPUPS Keesara", "36100200104"),
                ("MPPS నాగారం", "MPPS Nagaram", "36100200311"),
            ],
        },
    ],
}
GRADES_PER_SCHOOL = [(2, "A"), (3, "A"), (4, "A")]  # 3 classes per school
STUDENTS_PER_CLASS = (24, 34)


def reset_db() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed_hierarchy(db) -> dict:
    d = District(name_te=HIERARCHY["district"][0], name_en=HIERARCHY["district"][1])
    db.add(d)
    db.flush()
    classrooms: list[Classroom] = []
    schools: list[School] = []
    for m in HIERARCHY["mandals"]:
        mandal = Mandal(district_id=d.id, name_te=m["name"][0], name_en=m["name"][1])
        db.add(mandal)
        db.flush()
        for te, en, udise in m["schools"]:
            school = School(mandal_id=mandal.id, name_te=te, name_en=en, udise_code=udise)
            db.add(school)
            db.flush()
            schools.append(school)
            for grade, section in GRADES_PER_SCHOOL:
                c = Classroom(school_id=school.id, grade=grade, section=section)
                db.add(c)
                db.flush()
                classrooms.append(c)
                n = rng.randint(*STUDENTS_PER_CLASS)
                for roll in range(1, n + 1):
                    girl = rng.random() < 0.5
                    first = rng.choice(GIRL_NAMES if girl else BOY_NAMES)
                    sur = rng.choice(SURNAMES)
                    db.add(
                        Student(
                            classroom_id=c.id,
                            name_te=f"{first[0]} {sur[0]}",
                            name_en=f"{first[1]} {sur[1]}",
                            gender="F" if girl else "M",
                            roll_no=roll,
                            udise_id=f"{school.udise_code}{grade}{section}{roll:02d}",
                        )
                    )
    db.flush()
    return {"district": d, "schools": schools, "classrooms": classrooms}


def seed_personas(db, h: dict) -> None:
    first_school = h["schools"][0]
    first_class = next(c for c in h["classrooms"] if c.school_id == first_school.id and c.grade == 3)
    district = h["district"]
    mandal_id = first_school.mandal_id
    db.add_all(
        [
            User(
                name_te="లక్ష్మి టీచర్",
                name_en="Lakshmi (Teacher)",
                role="teacher",
                scope_type="classroom",
                scope_id=first_class.id,
                title_te=f"ఉపాధ్యాయురాలు · 3-A · {first_school.name_te}",
                title_en=f"Teacher · Class 3-A · {first_school.name_en}",
            ),
            User(
                name_te="రమేష్ (HM)",
                name_en="Ramesh (Headmaster)",
                role="hm",
                scope_type="school",
                scope_id=first_school.id,
                title_te=f"ప్రధానోపాధ్యాయుడు · {first_school.name_te}",
                title_en=f"Headmaster · {first_school.name_en}",
            ),
            User(
                name_te="సునీత (MEO)",
                name_en="Sunitha (MEO)",
                role="meo",
                scope_type="mandal",
                scope_id=mandal_id,
                title_te="మండల విద్యాధికారి · షామీర్‌పేట",
                title_en="Mandal Education Officer · Shamirpet",
            ),
            User(
                name_te="వెంకటేశ్వర్లు (DEO)",
                name_en="Venkateswarlu (DEO)",
                role="deo",
                scope_type="district",
                scope_id=district.id,
                title_te=f"జిల్లా విద్యాధికారి · {district.name_te}",
                title_en=f"District Education Officer · {district.name_en}",
            ),
            User(
                name_te="నిర్వాహకుడు",
                name_en="Admin (SCERT)",
                role="admin",
                scope_type="all",
                scope_id=None,
                title_te="SCERT · అకడమిక్ బృందం",
                title_en="SCERT · Academic team",
            ),
        ]
    )
    db.flush()


def seed_cycles(db) -> list[AssessmentCycle]:
    today = date.today()
    c1 = AssessmentCycle(
        name="Cycle 1 · Baseline", starts_on=today - timedelta(days=70), ends_on=today - timedelta(days=50)
    )
    c2 = AssessmentCycle(
        name="Cycle 2 · Midline",
        starts_on=today - timedelta(days=14),
        ends_on=today + timedelta(days=14),
        is_current=True,
    )
    db.add_all([c1, c2])
    db.flush()
    return [c1, c2]


def seed_passages(db) -> dict[str, dict[str, list[Passage]]]:
    content = get_content()
    by_lang_level: dict[str, dict[str, list[Passage]]] = {"te": {}, "en": {}}
    problems = 0
    for lang in ("te", "en"):
        f = content.seed_passages(lang)
        for sp in f.passages:
            frozen = freeze_passage(content, lang=lang, level=sp.level, mode=sp.mode, text=sp.text, items=sp.items)
            if not frozen.validation.ok:
                problems += 1
                print(f"  ! {sp.slug}: {frozen.validation.violations}")
            p = Passage(
                slug=sp.slug,
                lang=lang,
                level=sp.level,
                mode=sp.mode,
                title=sp.title,
                text=frozen.text,
                tokens=frozen.tokens_json,
                items=frozen.items,
                sentences=frozen.sentences,
                metrics={
                    **frozen.validation.metrics,
                    "validation_ok": frozen.validation.ok,
                    "violations": frozen.validation.violations,
                },
                status=PassageStatus.seed.value,
                source=f.source,
                topic=sp.topic,
                grade_hint=sp.grade_hint,
                difficulty=sp.difficulty,
                rules_version=content.rules_version,
            )
            db.add(p)
            db.flush()
            by_lang_level[lang].setdefault(sp.level, []).append(p)
    if problems:
        print(f"  {problems} seed passage(s) fail the level validator - review content/passages/*.yaml")
    return by_lang_level


LEVEL_WCPM = {"sentence": (15, 35), "paragraph": (30, 55), "story": (45, 80)}


def _fake_result(
    db, student: Student, passage: Passage, cycle: AssessmentCycle, level: str, when: datetime, lang: str
) -> None:
    content = get_content()
    n = len(passage.tokens)
    correct_ratio = rng.uniform(0.86, 0.99)
    attempted = max(1, int(n * rng.uniform(0.6, 1.0))) if passage.mode == "oral_reading" else n
    correct = max(0, min(attempted, round(attempted * correct_ratio)))
    wcpm = round(rng.uniform(*LEVEL_WCPM.get(level, (20, 40))), 1) if passage.mode == "oral_reading" else None
    duration = round(rng.uniform(35, 60), 1)
    a = Assessment(
        student_id=student.id,
        passage_id=passage.id,
        cycle_id=cycle.id,
        lang=lang,
        level_attempted=passage.level,
        mode=passage.mode,
        consent=True,
        research_consent=False,
        status=AssessmentStatus.done.value,
        progress="done",
        audio_path=None,
        audio_duration_s=duration,
        read_duration_s=duration,
        created_at=when,
        updated_at=when,
        finished_at=when,
    )
    db.add(a)
    db.flush()
    marks = ["read"] * correct + rng.choices(["substituted", "mispronounced", "skipped"], k=attempted - correct)
    rng.shuffle(marks)
    marks += ["not_reached"] * (n - attempted)
    t = 0.0
    for tok, mark in zip(passage.tokens, marks, strict=False):
        dur = rng.uniform(0.25, 0.7)
        db.add(
            WordResult(
                assessment_id=a.id,
                index=tok["index"],
                expected=tok["surface"],
                heard=None if mark in {"read", "not_reached", "skipped"} else tok["surface"][:-1] or tok["surface"],
                mark=mark,
                start_s=round(t, 2) if mark != "not_reached" else None,
                end_s=round(t + dur, 2) if mark != "not_reached" else None,
                score=round(rng.uniform(0.6, 0.95), 3) if mark == "read" else round(rng.uniform(0.05, 0.4), 3),
                source="model",
                detail={"seed": True},
            )
        )
        t += dur
    passed = level == passage.level
    db.add(
        AssessmentResult(
            assessment_id=a.id,
            words_total=n,
            words_attempted=attempted,
            words_correct=correct,
            wcpm=wcpm,
            accuracy=round(correct / attempted, 3),
            passed=passed,
            level=level,
            suggestion="up" if passed and content.levels.next_up(level) else ("down" if not passed else None),
            tarl_group=level,
            activity_id=f"{lang}_{level}_seed",
            patterns=[],
            quality={"seed": True},
            provenance={"seed": True, "rules_version": content.rules_version},
            latencies={"total": round(rng.uniform(6, 11), 1)},
            created_at=when,
        )
    )


def seed_results(db, h: dict, cycles: list[AssessmentCycle], passages: dict) -> None:
    content = get_content()
    ladder = content.levels.ladder
    students = db.query(Student).all()
    for s in students:
        grade = s.classroom.grade
        base_idx = {2: 2, 3: 3, 4: 4}.get(grade, 3) + rng.choice([-2, -1, -1, 0, 0, 0, 1])
        base_idx = max(0, min(len(ladder) - 1, base_idx))
        for lang in ("te", "en"):
            # Cycle 1 for ~85% of children
            if rng.random() < 0.85:
                lvl1 = ladder[max(0, base_idx - (1 if lang == "en" else 0))]
                attempt_level = lvl1 if lvl1 != "beginner" else "letter"
                plist = passages[lang].get(attempt_level) or passages[lang].get("word")
                if plist:
                    when = datetime.combine(cycles[0].starts_on, datetime.min.time(), tzinfo=UTC) + timedelta(
                        days=rng.randint(0, 15), hours=rng.randint(9, 15)
                    )
                    _fake_result(db, s, rng.choice(plist), cycles[0], lvl1, when, lang)
                    # Cycle 2 for ~70%: move up for ~45%, same ~45%, down ~10%
                    if rng.random() < 0.7:
                        r = rng.random()
                        idx1 = ladder.index(lvl1)
                        idx2 = min(len(ladder) - 1, idx1 + 1) if r < 0.45 else (max(0, idx1 - 1) if r > 0.9 else idx1)
                        lvl2 = ladder[idx2]
                        attempt2 = lvl2 if lvl2 != "beginner" else "letter"
                        plist2 = passages[lang].get(attempt2) or plist
                        when2 = datetime.combine(cycles[1].starts_on, datetime.min.time(), tzinfo=UTC) + timedelta(
                            days=rng.randint(0, 10), hours=rng.randint(9, 15)
                        )
                        _fake_result(db, s, rng.choice(plist2), cycles[1], lvl2, when2, lang)
    db.flush()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="drop and recreate all tables first")
    parser.add_argument("--no-results", action="store_true", help="skip synthetic assessment results")
    args = parser.parse_args()

    if args.reset:
        print("Resetting database …")
        reset_db()
    else:
        init_db()

    db = SessionLocal()
    try:
        if db.query(District).count():
            print("Database already seeded. Use --reset to start over.")
            return
        print("Seeding hierarchy …")
        h = seed_hierarchy(db)
        print("Seeding personas …")
        seed_personas(db, h)
        print("Seeding cycles …")
        cycles = seed_cycles(db)
        print("Seeding passages (validated + frozen) …")
        passages = seed_passages(db)
        if not args.no_results:
            print("Seeding two cycles of synthetic results (DEMO DATA) …")
            seed_results(db, h, cycles, passages)
        db.commit()
        print(
            f"Done: {db.query(Student).count()} students, {db.query(Passage).count()} passages, "
            f"{db.query(Assessment).count()} assessments."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
