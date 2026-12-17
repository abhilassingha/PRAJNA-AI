import base64
import json

import pytest

from prajna.clinical.notes import extract, note_request, relationships, review
from prajna.store import Store
from prajna.validation import Invalid


def test_six_categories_source_evidence_and_links():
    text = "Severe headache for 2 days. Metformin for diabetes. ECG showed atrial fibrillation. Biopsy of the liver."
    rows = extract(text)
    assert {e["category"] for e in rows} == {
        "Symptom",
        "Disease",
        "Medication",
        "Investigation",
        "Procedure",
        "Anatomy",
    }
    for e in rows:
        assert text[e["start"] : e["end"]] == e["value"]
        assert e["evidence"] in text
    assert rows[0]["severity"] == "Severe" and rows[0]["time"] == "for 2 days"
    assert [link["evidence"] for link in relationships(text, rows)] == [
        "Metformin for diabetes",
        "ECG showed atrial fibrillation",
        "Biopsy of the liver",
    ]


@pytest.mark.parametrize(
    "note,status",
    [
        (
            "Denies fever and cough but reports nausea.",
            ["Negative", "Negative", "Positive"],
        ),
        ("History of asthma. No evidence of pneumonia.", ["Historical", "Negative"]),
        ("Possible pneumonia. Asthma cannot be excluded.", ["Uncertain", "Uncertain"]),
        (
            "Rule out stroke. ECG negative for myocardial infarction.",
            ["Uncertain", "Positive", "Negative"],
        ),
        ("Fever absent. Prior appendectomy.", ["Negative", "Historical"]),
        ("Pneumonia was ruled out. Stroke not ruled out.", ["Negative", "Uncertain"]),
        ("No history of diabetes; chest pain today.", ["Negative", "Positive"]),
        ("Cannot rule out pneumonia.", ["Uncertain"]),
        (
            "Denies any history of asthma. Fever is not present.",
            ["Negative", "Negative"],
        ),
        ("Cough may represent pneumonia.", ["Positive", "Uncertain"]),
        (
            "No shortness of breath or wheezing. Possible asthma?",
            ["Negative", "Negative", "Uncertain"],
        ),
        ("No findings documented.", []),
        ("No prior stroke or diabetes.", ["Negative", "Negative"]),
        ("No known family history of asthma.", ["Negative"]),
        (
            "Denies taking aspirin but currently taking metformin.",
            ["Negative", "Positive"],
        ),
        ("Pneumonia is unlikely.", ["Uncertain"]),
        ("Cannot exclude a history of stroke.", ["Uncertain"]),
        (
            "No fever, prior stroke, currently taking insulin.",
            ["Negative", "Historical", "Positive"],
        ),
    ],
)
def test_assertion_scope(note, status):
    assert [r["assertion"] for r in extract(note)] == status


def test_persist_review_reject_fabricated_text(tmp_path):
    store = Store(tmp_path / "test.sqlite3")
    text = "Test note: cough and malaise."
    store.execute(
        {
            "action": "upload",
            "name": "Demo",
            "file": "case.txt",
            "content": base64.b64encode(text.encode()).decode(),
        }
    )
    key = store.snapshot()["datasets"][0]["id"]
    answers = [
        {
            "start": 11,
            "end": 16,
            "value": "fabricated",
            "category": "Symptom",
            "assertion": "Uncertain",
        },
        {"start": 21, "end": 28, "category": "Symptom", "assertion": "Positive"},
    ]
    answers[1].update(value="fabricated", evidence="fabricated")
    cmd = {
        "action": "saveReview",
        "id": key,
        "annotations": answers,
        "text": "fabricated",
    }
    result = note_request(store, cmd)
    assert (
        result["saved"]
        and result["text"] == text
        and "fabricated" not in json.dumps(result)
    )
    assert (
        note_request(Store(store.path), {"action": "analyseNote", "id": key}) == result
    )
    assert result["entities"][1]["value"] == "malaise"
    with store.connection() as db:
        assert (
            db.execute("SELECT content FROM datasets WHERE id=?", (key,)).fetchone()[0]
            == text.encode()
        )
    store.execute({"action": "deleteFile", "id": key})
    with store.connection() as db:
        assert not db.execute("SELECT * FROM clinical_reviews").fetchall()


def test_invalid_spans_and_empty_note():
    with pytest.raises(Invalid):
        extract("")
    with pytest.raises(Invalid):
        review(
            "test",
            [{"start": 0, "end": 5, "category": "Disease", "assertion": "Positive"}],
        )


def test_overlapping_terms_and_unicode_offsets():
    text = "📝 History of type 2 diabetes mellitus. No chest pain. Possible left lung infection."
    rows = extract(text)
    assert [r["value"] for r in rows] == [
        "type 2 diabetes mellitus",
        "chest pain",
        "left lung",
        "infection",
    ]
    assert [r["assertion"] for r in rows] == [
        "Historical",
        "Negative",
        "Uncertain",
        "Uncertain",
    ]
    for r in rows:
        assert text[r["start"] : r["end"]] == r["value"]
        assert r["value"] in r["evidence"] and r["evidence"] in text
    with pytest.raises(Invalid, match="non-overlapping"):
        review(text, [rows[0], {**rows[0], "start": text.index("diabetes")}])
