import base64
import csv
import io
import json
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader

from prajna.privacy.engine import run, transform
from prajna.privacy.metrics import assess
from prajna.privacy.profile import profile, read_table, suggest
from prajna.privacy.service import export, privacy_request
from prajna.store import Store
from prajna.validation import Invalid

STAMP = "2026-04-01T00:00:00+00:00"
DATA = (Path(__file__).resolve().parents[1] / "samples/privacy-demo.csv").read_bytes()


def proposed(t, **settings):
    rules = [
        {
            "role": col["role"],
            "method": col["method"],
            "width": 3 if col["method"] == "Prefix" else 10,
            "rare": 0,
        }
        for col in profile(t)["columns"]
    ]
    return {"k": 3, "suppress": False, "pseudonym": False, "rules": rules, **settings}


@pytest.mark.parametrize(
    "header,value,role",
    [
        ("patient_name", "Test", "Direct"),
        ("email", "a", "Direct"),
        ("x", "a@example.invalid", "Direct"),
        ("contact_field", "+1 555 123 1234", "Direct"),
        ("x", "+1 555 123 1234", "Direct"),
        ("street address", "test", "Direct"),
        ("patientID", "01", "Direct"),
        ("MedicalRecordNumber", "x", "Direct"),
        ("mrn", "5", "Direct"),
        ("Age", "22", "Quasi"),
        ("Date of birth", "2010-01-01", "Quasi"),
        ("zipCode", "02101", "Quasi"),
        ("gender", "A", "Quasi"),
        ("district", "A", "Quasi"),
        ("diagnosis", "A", "Sensitive"),
        ("BMI", "25", "Sensitive"),
        ("clinical_condition", "A", "Sensitive"),
        ("glucose", "88", "Sensitive"),
        ("treatment", "A", "Sensitive"),
        ("misc", "x", "Review"),
    ],
)
def test_classification(header, value, role):
    assert suggest(header, [value], "Categorical")[0] == role


def test_profile_missing_duplicate_and_cardinality():
    t = read_table(
        "JSON",
        b'[{"age":10,"zip":"001"},{"age":10,"zip":"001"},{"age":20,"zip":null},{"age":null}]',
    )
    p = profile(t)
    assert (p["rows"], p["duplicates"], p["missing"]) == (4, 1, 3)
    age, zip_code = p["columns"]
    assert age["cardinality"] == pytest.approx(2 / 3)
    assert age["mean"] == pytest.approx(40 / 3)
    assert zip_code["type"] == "Categorical"
    assert p["preview"][0][1] == "001"


@pytest.mark.parametrize(
    "value,method,width,expected",
    [
        ("2020-02-29", "Year", 1, "2020"),
        ("2000-04-02", "Age band", 5, "25–29"),
        ("2001-04-01", "Age band", 5, "25–29"),
        ("2001-04-02", "Age band", 5, "20–24"),
        ("01234", "Prefix", 2, "01"),
        ("20", "Interval", 10, "[20, 30)"),
        ("-0.1", "Interval", 5, "[-5, 0)"),
        (None, "Prefix", 1, None),
    ],
)
def test_transformations(value, method, width, expected):
    assert transform(value, method, width, date(2026, 4, 1)) == expected


@pytest.mark.parametrize(
    "value,method",
    [("2020-02-30", "Year"), ("2030-01-01", "Age band"), ("a", "Interval")],
)
def test_bad_transforms_fail_closed(value, method):
    with pytest.raises(Invalid):
        transform(value, method, 5, date(2026, 4, 1))


def test_multiple_quasi_and_missing_values():
    rows = [("a", None, "x"), ("a", None, "y"), ("a", "b", None), ("c", "b", "x")]
    m = assess(rows, [0, 1], [(2, "dx", True)], 2)
    assert (m["minimum"], m["small"], m["groups"], m["below"], m["coverage"]) == (
        1,
        2,
        3,
        2,
        0.5,
    )
    assert m["belowRows"] == [[3, 1], [4, 1]]
    assert m["histogram"] == [(1, 2), (2, 1)]
    assert m["attributes"] == [{"name": "dx", "l": 0, "t": 0.75}]
    assert assess(rows, [], [], 2) is None
    assert assess([], [0], [], 2) is None


def test_k_l_t_utility_and_direct_suppression():
    t = read_table("CSV", DATA)
    output, r = run(t, proposed(t, suppress=True), STAMP, b"key")
    assert output.names == ["age", "zip_code", "diagnosis", "bmi"]
    assert output.rows[0][:2] == ("[20, 30)", "043")
    assert r["identifiers"] == 30
    assert r["before"]["minimum"] == 1
    assert r["before"]["below"] == 10
    assert r["after"]["minimum"] == 4
    assert r["after"]["coverage"] == 1
    assert r["after"]["attributes"] == [
        {"name": "diagnosis", "l": 2, "t": 0.25},
        {"name": "bmi", "l": 4, "t": None},
    ]
    assert r["removed"] == 2
    u = r["utility"]
    assert u["retention"] == 0.8
    assert u["suppression"] == pytest.approx(0.2)
    assert u["columns"] == 4 / 7
    assert u["loss"] == pytest.approx(54 / 70)
    assert u["beforeMissing"] == 1 / 70 and u["afterMissing"] == 0
    assert u["fields"][2]["shift"] == pytest.approx(0.075)
    assert u["fields"][3]["after"]["mean"] == pytest.approx(23.775)
    assert len(t.rows) == 10 and t.rows[0][0] == "Demo A"


def test_rare_masking_before_grouping():
    t = read_table("CSV", b"city,diagnosis\na,A\na,A\nb,B\nc,B")
    plan = proposed(t, suppress=True, k=2)
    plan["rules"][0]["rare"] = 2
    output, r = run(t, plan, STAMP, b"key")
    assert r["masked"] == [2, 0] and output.rows[-1] == (None, "B")
    assert r["removed"] == 0 and r["after"]["minimum"] == 2
    assert r["utility"]["afterMissing"] == 0.25


def test_review_correction_and_removed_quasi():
    t = read_table("CSV", b"custom,city,diagnosis\n1,a,x\n1,b,y")
    plan = proposed(t)
    with pytest.raises(Invalid):
        run(t, plan, STAMP, b"key")
    plan["rules"][0].update(role="Quasi", method="Keep")
    plan["rules"][1].update(method="Remove")
    output, r = run(t, plan, STAMP, b"key")
    assert output.names == ["custom", "diagnosis"]
    assert r["before"]["minimum"] == 1 and r["after"]["minimum"] == 2
    assert any("flagged" in warning for warning in r["warnings"])


@pytest.mark.parametrize(
    "kind,raw", [("CSV", b""), ("CSV", b"age\n"), ("JSON", b"[]"), ("TXT", b"abc")]
)
def test_empty_or_unsupported(kind, raw):
    with pytest.raises(Invalid):
        read_table(kind, raw)


@pytest.mark.parametrize(
    "setting",
    [{"k": 1}, {"k": True}, {"rules": []}, {"suppress": "no"}, {"pseudonym": 1}],
)
def test_bad_plan(setting):
    t = read_table("CSV", DATA)
    with pytest.raises(Invalid):
        run(t, proposed(t, **setting), STAMP, b"key")


def test_forbid_direct_and_invalid_prefix():
    t = read_table("CSV", DATA)
    for index, rule in [(0, {"method": "Keep"}), (4, {"width": 0}), (4, {"rare": -2})]:
        plan = proposed(t)
        plan["rules"][index].update(rule)
        with pytest.raises(Invalid):
            run(t, plan, STAMP, b"key")


def test_fully_suppressed():
    t = read_table("CSV", DATA)
    out, result = run(t, proposed(t, k=11, suppress=True), STAMP, b"k")
    assert result["removed"] == 10 and result["after"] is None
    assert result["utility"]["afterMissing"] is None
    with pytest.raises(Invalid):
        export(out, "csv")


def test_downloads_replay_and_delete(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    project = store.execute(
        {
            "action": "upload",
            "file": "private.csv",
            "content": base64.b64encode(DATA).decode(),
            "name": "Demo",
        }
    )
    key = store.snapshot()["datasets"][0]["id"]

    def request(action, **options):
        return privacy_request(store, {"action": action, "id": key, **options})

    assert "result" not in request("profile") and store.snapshot()["runs"] == []
    plan = proposed(read_table("CSV", DATA), pseudonym=True)
    first = request("protect", plan=plan)["result"]
    second = request("protect", plan={**plan, "suppress": True})["result"]
    assert (
        first["preview"] == second["preview"] == request("profile")["result"]["preview"]
    )
    assert len(store.snapshot()["runs"]) == 1
    with pytest.raises(Invalid):
        request("exportPrivacy", created=first["created"], format="csv")
    files = {
        fmt: request("exportPrivacy", created=second["created"], format=fmt)
        for fmt in ("csv", "json", "pdf")
    }
    data = json.loads(files["json"])
    assert len(data) == 8 and len({row["record_token"] for row in data}) == 8
    assert data == list(csv.DictReader(io.StringIO(files["csv"].decode("utf-8-sig"))))
    assert all(
        b"example.invalid" not in payload and b"Demo A" not in payload
        for payload in files.values()
    )
    report = "".join(
        page.extract_text() for page in PdfReader(io.BytesIO(files["pdf"])).pages
    )
    assert all(
        text in report
        for text in [
            "PRAJÑA AI",
            "Privacy assessment",
            "Utility analysis",
            "0.2500",
            "Pseudonymised",
        ]
    )
    assert all(
        text not in report
        for text in [
            "private.csv",
            "example.invalid",
            "Demo A",
            data[0]["record_token"],
        ]
    )
    store.execute({"action": "deleteProject", "id": project})
    assert store.snapshot()["runs"] == []


def test_export_safety():
    t = read_table("JSON", b'[{"age":-5,"dx":" =1+2"}]')
    assert json.loads(export(t, "json"))[0]["dx"] == " =1+2"
    assert list(csv.reader(io.StringIO(export(t, "csv").decode("utf-8-sig"))))[1] == [
        "-5",
        "' =1+2",
    ]


def test_metrics_against_independent_half_l1_reference():
    """Cover 9,330 small tables, including ties, duplicates and blank groups."""
    from fractions import Fraction
    from itertools import product

    possible = list(product(("north", None), ("a", "b", None)))
    for n in range(1, 6):
        for rows in product(possible, repeat=n):
            actual = assess(rows, [0], [(1, "dx", True)], 3)
            population = [v for _, v in rows]
            groups = [
                [v for key, v in rows if key == k] for k in {key for key, _ in rows}
            ]
            assert actual["minimum"] == min(map(len, groups))
            assert actual["small"] == sum(len(g) < 3 for g in groups)
            assert actual["coverage"] == sum(len(g) for g in groups if len(g) >= 3) / n
            a = actual["attributes"][0]
            assert a["l"] == min(len(set(g) - {None}) for g in groups)
            if set(population) == {None}:
                assert a["t"] is None
            else:
                reference = max(
                    sum(
                        abs(
                            Fraction(g.count(v), len(g))
                            - Fraction(population.count(v), n)
                        )
                        for v in set(population)
                    )
                    / 2
                    for g in groups
                )
                assert a["t"] == float(reference)


def test_distance_and_display_at_boundaries():
    from collections import Counter

    from prajna.privacy.metrics import distance
    from prajna.privacy.report import percent, tv_label

    distribution = Counter(range(10))
    assert distance(distribution, 10, distribution, 10) == 0
    assert distance(distribution, 10, Counter(), 0) is None
    assert distance(Counter(), 0, distribution, 10) is None
    assert percent(49999 / 50000) == ">99.99%"
    assert tv_label(1 / 50000) == "<0.0001"


def test_blank_groups_and_missing_categories():
    t = read_table(
        "JSON", b'[{"city":null,"diagnosis":null},{"city":" ","diagnosis":" "}]'
    )
    output, r = run(t, proposed(t, k=2), STAMP, b"key")
    assert output.rows == [(None, None), (None, None)]
    assert r["after"]["minimum"] == 2
    assert r["after"]["attributes"] == [{"name": "diagnosis", "l": 0, "t": None}]
    assert any("grouping values are missing" in w for w in r["warnings"])
    t.rows.clear()
    with pytest.raises(Invalid, match="no source records"):
        run(t, proposed(t), STAMP, b"key")


def test_missing_grouping_is_unavailable_and_cannot_suppress():
    t = read_table("CSV", b"diagnosis\nA\nB")
    _, r = run(t, proposed(t), STAMP, b"key")
    assert r["before"] is None and r["after"] is None
    with pytest.raises(Invalid, match="quasi-identifier"):
        run(t, proposed(t, suppress=True), STAMP, b"key")


@pytest.mark.parametrize("method", ["Keep", "Prefix", "Interval", "Year", "Age band"])
def test_direct_field_never_accepts_retaining_method(method):
    t = read_table("CSV", DATA)
    plan = proposed(t, pseudonym=True)
    plan["rules"][0].update(method=method, falsePositive=True)
    with pytest.raises(Invalid, match="remove all direct"):
        run(t, plan, STAMP, b"key")


def test_unreviewed_direct_override_blocks_replay_and_exports(tmp_path):
    store = Store(tmp_path / "qa.sqlite3")
    raw = b"study_id,city\ntrial-a,north\ntrial-b,south"
    store.execute(
        {
            "action": "upload",
            "file": "test.csv",
            "name": "Demo",
            "content": base64.b64encode(raw).decode(),
        }
    )
    key = store.snapshot()["datasets"][0]["id"]
    t = read_table("CSV", raw)
    plan = proposed(t)
    plan["rules"][0].update(role="Quasi", method="Keep")
    with pytest.raises(Invalid, match="false positive"):
        privacy_request(store, {"action": "protect", "id": key, "plan": plan})
    assert not store.snapshot()["runs"]
    with store.connection() as db:
        db.execute(
            "INSERT INTO privacy_runs VALUES(?,?,?,?,?)",
            (key, STAMP, json.dumps(plan), b"key", 0),
        )
    result = privacy_request(store, {"action": "profile", "id": key})
    assert "result" not in result and result["reviewPlan"] == plan
    with pytest.raises(Invalid, match="false positive"):
        privacy_request(
            store,
            {"action": "exportPrivacy", "format": "csv", "id": key, "created": STAMP},
        )
    plan["rules"][0]["falsePositive"] = True
    result = privacy_request(store, {"action": "protect", "id": key, "plan": plan})
    assert "study_id" in result["result"]["names"]
    assert any("flagged" in w for w in result["result"]["warnings"])


@pytest.mark.parametrize(
    "kind,raw",
    [
        ("CSV", DATA),
        (
            "JSON",
            b'[{"patient_id":"SYN001","age":21,"dx":null},{"patient_id":"SYN002","age":22,"dx":"Y"}]',
        ),
    ],
)
def test_source_bytes_unchanged_after_replay_and_all_exports(tmp_path, kind, raw):
    from hashlib import sha256

    store = Store(tmp_path / "qa.sqlite3")
    store.execute(
        {
            "action": "upload",
            "file": "test." + kind,
            "name": "Demo",
            "content": base64.b64encode(raw).decode(),
        }
    )
    key = store.snapshot()["datasets"][0]["id"]

    def check_source():
        with store.connection() as db:
            content, digest = db.execute(
                "SELECT content,digest FROM datasets WHERE id=?", (key,)
            ).fetchone()
            assert content == raw and digest == sha256(raw).hexdigest()

    check_source()
    plan = proposed(read_table(kind, raw), k=2, suppress=True, pseudonym=True)
    r = privacy_request(store, {"action": "protect", "plan": plan, "id": key})["result"]
    check_source()
    assert privacy_request(store, {"action": "profile", "id": key})["result"] == r
    for fmt in ("csv", "json", "pdf"):
        assert privacy_request(
            store,
            {
                "action": "exportPrivacy",
                "format": fmt,
                "id": key,
                "created": r["created"],
            },
        )
        check_source()
