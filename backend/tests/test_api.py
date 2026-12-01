import io
import time

import numpy as np
import soundfile as sf
from app.speech.fake import FakeSpeech

from .conftest import login


def _wav(seconds: float = 12.0) -> bytes:
    rng = np.random.default_rng(1)
    buf = io.BytesIO()
    sf.write(
        buf,
        (rng.standard_normal(int(16000 * seconds)) * 0.05).astype(np.float32),
        16000,
        format="WAV",
        subtype="PCM_16",
    )
    return buf.getvalue()


def test_pin_and_personas(client, seeded):
    assert client.post("/api/auth/pin", json={"pin": "0000"}).status_code == 401
    r = client.get("/api/auth/personas")
    assert r.status_code == 200 and len(r.json()) == 3


def test_scope_enforced(client, seeded):
    teacher, students = seeded["teacher"], seeded["students"]
    login(client, teacher.id)
    assert client.get(f"/api/students/{students[0].id}").status_code == 200
    assert client.get(f"/api/students/{students[1].id}").status_code == 403
    assert (
        client.get(
            "/api/dashboard/summary", params={"scope_type": "district", "scope_id": seeded["district"].id}
        ).status_code
        == 403
    )
    login(client, seeded["deo"].id)
    assert client.get(f"/api/students/{students[1].id}").status_code == 200


def test_content_meta_and_passages(client, seeded):
    login(client, seeded["teacher"].id)
    meta = client.get("/api/content/meta").json()
    assert meta["ladder"][-1] == "story"
    assert list(meta["difficulties"]) == ["low", "medium", "high"]
    ps = client.get("/api/passages", params={"lang": "te", "level": "story"}).json()
    assert len(ps) >= 3 and all(p["word_count"] >= 70 for p in ps)
    # ordered easiest first within the level
    order = {"low": 0, "medium": 1, "high": 2}
    assert [order[p["difficulty"]] for p in ps] == sorted(order[p["difficulty"]] for p in ps)
    for d in ("low", "medium", "high"):
        got = client.get("/api/passages", params={"lang": "te", "level": "story", "difficulty": d}).json()
        assert got and {p["difficulty"] for p in got} == {d}
    assert client.get("/api/passages", params={"difficulty": "extreme"}).status_code == 422


def test_add_passage_validates(client, seeded):
    login(client, seeded["hm"].id)
    bad = client.post(
        "/api/passages", json={"lang": "te", "level": "story", "mode": "oral_reading", "title": "x", "text": "ఒక కాకి."}
    )
    assert bad.status_code == 422
    ok = client.post(
        "/api/passages",
        json={
            "lang": "en",
            "level": "word",
            "mode": "word_list",
            "title": "CVC 3",
            "items": ["cat", "dog", "sun", "pen", "cup", "hat", "pig", "bus"],
        },
    )
    assert ok.status_code == 200 and ok.json()["word_count"] == 8
    assert ok.json()["difficulty"] == "medium"  # default when not given
    body = {**ok.json(), "title": "CVC 3", "difficulty": "high"}
    edited = client.put(f"/api/passages/{ok.json()['id']}", json=body)
    assert edited.status_code == 200 and edited.json()["difficulty"] == "high"


def test_full_assessment_flow(client, seeded):
    login(client, seeded["teacher"].id)
    student = seeded["students"][0]
    sug = client.get("/api/assessments/suggest", params={"student_id": student.id, "lang": "en"}).json()
    assert sug["level"] == "paragraph" and sug["passage_id"]
    FakeSpeech.script = {
        "transcript": "ravi has a red kite he takes it to the field the wind is strong today",
        "default_score": 0.8,
    }
    r = client.post(
        "/api/assessments",
        data={"student_id": student.id, "passage_id": sug["passage_id"], "lang": "en", "consent": "true"},
        files={"audio": ("clip.wav", _wav(), "audio/wav")},
    )
    assert r.status_code == 201, r.text
    aid = r.json()["id"]
    for _ in range(50):
        a = client.get(f"/api/assessments/{aid}").json()
        if a["status"] in {"done", "failed", "needs_rerecord"}:
            break
        time.sleep(0.1)
    assert a["status"] == "done", a
    assert a["result"]["words_attempted"] > 0
    assert any(w["mark"] == "not_reached" for w in a["words"])
    pdf = client.get(f"/api/assessments/{aid}/sheet.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    ov = client.post(f"/api/assessments/{aid}/override", json={"level": "story", "reason": "teacher judgement"})
    assert ov.json()["result"]["final_level"] == "story"
    FakeSpeech.script = {}
    # QA #12: "Save anyway" (force) must not rewrite the text earlier results are indexed against.
    p = client.get(f"/api/passages/{sug['passage_id']}").json()
    body = {k: p[k] for k in ("lang", "level", "mode", "title")} | {"text": p["text"] + " Extra words.", "force": True}
    put = client.put(f"/api/passages/{p['id']}", json=body)
    assert put.status_code == 409 and put.json()["detail"]["reason"] == "passage_in_use"


def test_silence_rejected(client, seeded):
    login(client, seeded["teacher"].id)
    student = seeded["students"][0]
    sug = client.get("/api/assessments/suggest", params={"student_id": student.id, "lang": "te"}).json()
    buf = io.BytesIO()
    sf.write(buf, np.zeros(16000 * 5, dtype=np.float32), 16000, format="WAV", subtype="PCM_16")
    r = client.post(
        "/api/assessments",
        data={"student_id": student.id, "passage_id": sug["passage_id"], "lang": "te", "consent": "true"},
        files={"audio": ("clip.wav", buf.getvalue(), "audio/wav")},
    )
    assert r.status_code == 422 and r.json()["detail"]["reason"] == "silence"


def test_item_check_flow(client, seeded):
    login(client, seeded["teacher"].id)
    student = seeded["students"][0]
    passage = client.get("/api/passages", params={"lang": "te", "level": "letter"}).json()[0]
    r = client.post(
        "/api/assessments",
        data={"student_id": student.id, "passage_id": passage["id"], "lang": "te", "consent": "true"},
    )
    assert r.status_code == 201 and r.json()["status"] == "draft"
    aid = r.json()["id"]
    marks = ["correct"] * (passage["word_count"] - 1) + ["incorrect"]
    done = client.post(f"/api/assessments/{aid}/items", json={"marks": marks}).json()
    assert done["status"] == "done" and done["result"]["level"] == "letter"


def test_dashboard_summary_and_csv(client, seeded):
    login(client, seeded["hm"].id)
    r = client.get("/api/dashboard/summary", params={"lang": "te"})
    assert r.status_code == 200
    body = r.json()
    assert body["kpis"]["students_total"] == 1 and body["units"][0]["type"] == "classroom"
    csv = client.get("/api/dashboard/export.csv", params={"lang": "te"})
    assert csv.status_code == 200 and b"student_id" in csv.content


def test_breadcrumb_marks_ancestors_outside_scope(client, seeded):
    # QA #15: an HM must not get links to the mandal/district dashboards (they 403).
    login(client, seeded["hm"].id)
    crumbs = client.get("/api/dashboard/summary", params={"lang": "te"}).json()["breadcrumb"]
    assert {b["type"]: b["in_scope"] for b in crumbs} == {"district": False, "mandal": False, "school": True}


def test_archive_is_admin_only(client, seeded):
    # QA #13
    login(client, seeded["hm"].id)
    created = client.post(
        "/api/passages",
        json={
            "lang": "en",
            "level": "word",
            "mode": "word_list",
            "title": "CVC 9",
            "items": ["cat", "dog", "sun", "pen", "cup", "hat", "pig", "bus"],
        },
    ).json()
    assert client.post(f"/api/passages/{created['id']}/archive").status_code == 403


def test_spoken_letter_check_prefills_then_teacher_confirms(client, seeded):
    login(client, seeded["teacher"].id)
    student = seeded["students"][0]
    passage = next(
        p for p in client.get("/api/passages", params={"lang": "te", "level": "letter"}).json() if p["items"][0] == "అ"
    )
    # child: అ ఆ ఈ(for ఇ) ఈ ఉ, then stops
    FakeSpeech.script = {"letters": ["అ", "ఆ", "ఈ", "ఈ", "ఉ"]}
    try:
        r = client.post(
            "/api/assessments",
            data={"student_id": student.id, "passage_id": passage["id"], "lang": "te", "consent": "true"},
            files={"audio": ("clip.wav", _wav(10.0), "audio/wav")},
        )
        assert r.status_code == 201, r.text
        aid = r.json()["id"]
        for _ in range(50):
            a = client.get(f"/api/assessments/{aid}").json()
            if a["progress"] in {"suggested", "suggest_failed"}:
                break
            time.sleep(0.1)
    finally:
        FakeSpeech.script = {}
    assert a["status"] == "draft" and a["progress"] == "suggested", a
    sug = [w["mark"] for w in a["words"]]
    assert sug[:5] == ["read", "read", "mispronounced", "read", "read"]
    assert set(sug[5:]) == {"not_reached"}
    assert a["words"][2]["heard"] == "ఈ" and a["words"][0]["start"] is not None
    # the teacher agrees with everything but overrides letter 3
    marks = ["correct", "correct", "incorrect", "correct", "correct"] + ["unmarked"] * (len(sug) - 5)
    done = client.post(f"/api/assessments/{aid}/items", json={"marks": marks}).json()
    assert done["status"] == "done"
    assert done["result"]["quality"]["ai_agreement"] == 1.0
    assert done["words"][2]["detail"]["ai_mark"] == "mispronounced"
    assert client.get(f"/api/assessments/{aid}/snippet", params={"index": 0}).status_code == 200
