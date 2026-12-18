"""SAFE release boundaries and optional full-size Synthea acceptance checks."""

import base64
import csv
import hashlib
import io
import json
import zipfile

import pytest
from pypdf import PdfReader

from prajna.privacy.safe.assessment import defaults, describe, evaluate, risk
from prajna.privacy.safe.cohort import ARCHIVES, DIRECT, FIELDS
from prajna.privacy.safe.ingest import ingest
from prajna.privacy.safe.release import bundle
from prajna.privacy.safe.service import directory, handle
from prajna.store import Store
from prajna.validation import Invalid

STAMP = "2026-01-01T00:00:00Z"
MARKER = "QA_PRIVATE_452"


def archive(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return b.getvalue()


def sample():
    return archive(
        {
            "conditions.csv": "PATIENT,SYSTEM,CODE\n1,SNOMED-CT,101\n2,SNOMED-CT,102\n3,SNOMED-CT,101\n3,SNOMED-CT,101\n4,SNOMED-CT,101\n9,SNOMED-CT,123\nwrong\n",
            "folder/patients.csv": f"Id,FIRST,GENDER,BIRTHDATE,ZIP,STATE,EXTRA\n1,{MARKER},F,1980-01-01,02101,Massachusetts,123-45-6789\n2,,F,1981-01-01,02101,MA,\n3,,M,1980-01-01,02101,MA,\n4,,M,1980-01-01,02101,MA,\n5,,M,1961-01-01,02101,Firstname Lastname,\n",
        }
    )


def test_csv_inventory_and_classification():
    c = ingest(sample(), "CSV")
    assert c.records == 11 and c.links["Verified patient foreign keys"] == 5
    assert sum(c.issues.values()) == 2
    assert c.metadata["Duplicate CSV rows (included)"] == 1
    assert c.sources[0] == (1, 1)
    schema = {f[1]: f for f in c.schema}
    assert schema["EXTRA"][3:5] == [4, "Direct"]
    assert schema["BIRTHDATE"][4] == "Quasi" and schema["CODE"][4] == "Sensitive"
    assert (
        c.rows[0][FIELDS.index("state")] == "MA"
        and c.rows[-1][FIELDS.index("state")] is None
    )
    assert MARKER not in repr(c) and "123-45-6789" not in repr(c)


def test_thresholds_and_utility():
    c = ingest(sample(), "CSV")
    info = describe(c.table())
    plan = defaults(info)
    plan["k"] = 2
    output, r = evaluate(c, info, plan, STAMP, b"")
    assert r["before"]["minimum"] == 1 and r["after"]["minimum"] == 2
    assert r["after"]["histogram"] == [(2, 2)]
    assert r["after"]["attributes"] == [{"name": "first_condition", "l": 1, "t": 0.25}]
    assert output.rows[0] == ("40–49", "f", "02", "101")
    assert r["remaining"] == 4 and r["utility"]["retention"] == 0.8
    assert (
        r["utility"]["generalised"] == 1 and r["utility"]["fields"][1]["preserved"] == 1
    )
    plan["rules"][FIELDS.index("conditions")].update(method="Interval", width=4)
    _, grouped = evaluate(c, info, plan, STAMP, b"")
    # Values 1, 1, 2, 1, 0 all fall in [0, 4), with midpoint 1.5.
    assert grouped["utility"]["fields"][-1]["midpointMAE"] == pytest.approx(0.7)
    plan["k"] = 10
    output, r = evaluate(c, info, plan, STAMP, b"")
    assert (
        not output.rows and r["after"] is None and r["utility"]["afterMissing"] is None
    )


def test_missing_sensitive_data_and_rare_mask():
    c = ingest(archive({"patients.csv": "ID,GENDER\na,F\nb,F\nc,M\n"}), "CSV")
    info = describe(c.table())
    plan = defaults(info)
    assert all(
        a["l"] is None and a["t"] is None
        for a in risk(c.table(), info, plan)["attributes"]
    )
    plan["rules"][FIELDS.index("gender")]["rare"] = 2
    plan["suppress"] = False
    output, r = evaluate(c, info, plan, STAMP, b"")
    assert output.rows[-1] == (None,) and sum(r["masked"]) == 1


@pytest.mark.parametrize("field", DIRECT)
def test_no_direct_override(field):
    c = ingest(sample(), "CSV")
    info = describe(c.table())
    plan = defaults(info)
    plan["rules"][FIELDS.index(field)].update(
        role="Quasi", method="Keep", falsePositive=True
    )
    with pytest.raises(Invalid, match="locked"):
        evaluate(c, info, plan, STAMP, b"")


@pytest.mark.parametrize(
    "data",
    [
        b"broken",
        archive({}),
        archive({"../patients.csv": "ID\na"}),
        archive({"patients.csv": "ID\n"}),
        archive({"patients.csv": "ID\na\na"}),
        archive({"patients.csv": "ID,ID\na,b"}),
        archive({MARKER + ".xml": "bad"}),
    ],
)
def test_reject_invalid_archives(data):
    with pytest.raises(Invalid) as err:
        ingest(data, "CSV")
    assert MARKER not in str(err.value)


@pytest.mark.parametrize("fmt", ["STU3", "DSTU2"])
def test_linked_bundle(fmt):
    old = fmt == "DSTU2"
    link = "patient" if old else "subject"

    def condition(ref):
        return {
            "resource": {
                "resourceType": "Condition",
                link: {"reference": ref},
                "code": {
                    "coding": [{"system": "http://snomed.info/sct", "code": "123"}]
                },
            }
        }

    patient = {
        "resourceType": "Patient",
        "gender": "male",
        "id": MARKER,
        "name": [{"family": [MARKER] if old else MARKER}],
        "identifier": [{"value": MARKER, "type": {"coding": [{"code": "SB"}]}}],
    }
    obj = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {"resource": patient},
            condition("Patient/" + MARKER),
            condition("Patient/unknown"),
        ],
    }
    raw = archive(
        {"a.json": json.dumps(obj), "b.json": json.dumps(obj), "c.json": "bad"}
    )
    with pytest.raises(Invalid):
        ingest(raw, "STU3" if old else "DSTU2")
    c = ingest(raw, fmt)
    assert c.inventory["Patient"] == 1 and sum(c.issues.values()) == 2
    assert c.rows[0][FIELDS.index("conditions")] == "1"
    assert c.rows[0][FIELDS.index("national_id")] == "present"
    info = describe(c.table())
    plan = defaults(info)
    plan.update(suppress=False, pseudonym=True)
    out, _ = evaluate(c, info, plan, STAMP, b"test-key")
    result = bundle(out, fmt, plan)
    assert MARKER.encode() not in result
    p, d = json.loads(result)["entry"]
    assert d["resource"][link]["reference"] == p["fullUrl"]
    assert p["fullUrl"] != d["fullUrl"]
    plan["pseudonym"] = False
    with pytest.raises(Invalid):
        bundle(out, fmt, plan)


def test_ccda_blocks_entities_and_preserves_provenance():
    xml = f"""<ClinicalDocument xmlns="urn:hl7-org:v3"><recordTarget><patientRole>
    <id root="root" extension="{MARKER}"/><patient><name>{MARKER}</name>
    <birthTime value="19900122"/></patient></patientRole></recordTarget>
    <component><section><code code="11450-4"/><entry><act negationInd="true"/></entry></section></component></ClinicalDocument>"""
    attack = (
        '<!DOCTYPE ClinicalDocument [<!ENTITY x SYSTEM "file:///nonexistent">]>' + xml
    )
    c = ingest(archive({"bad.xml": attack, "valid.xml": xml}), "C-CDA")
    assert c.sources == [(1, 0)] and sum(c.issues.values()) == 1
    assert c.rows[0][FIELDS.index("birth_date")] == "1990-01-22"
    assert c.rows[0][FIELDS.index("conditions")] == "0" and MARKER not in repr(c)


def test_commit_and_replay(tmp_path):
    store = Store(tmp_path / "test.sqlite3")
    s = {}
    raw = sample()

    def call(op, **args):
        return handle(
            store,
            dict(action="safe" + op, dataset=hashlib.sha256(raw).hexdigest(), **args),
            s,
        )

    def start():
        return call("Start", format="CSV", content=base64.b64encode(raw).decode())

    assert "progress" in start()
    call("Cancel")
    with pytest.raises(Invalid):
        call("Next")

    def load():
        result = start()
        while "progress" in result:
            result = call("Next")
        return result

    plan = load()["plan"]
    plan.update(k=2, pseudonym=True, suppress=False)
    preview = call("Preview", plan=plan)
    with pytest.raises(Invalid):
        call("Export", format="csv", reviewed=True)
    run = call("Commit", ticket=preview["ticket"])["run"]
    with pytest.raises(Invalid):
        call("Commit", ticket=run)
    with pytest.raises(Invalid):
        call("Export", format="csv", run=run)
    data = call("Export", format="csv", reviewed=True, run=run)
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert len({r["record_token"] for r in rows}) == 5
    assert MARKER.encode() not in data
    assert (tmp_path / "safe-token.key").stat().st_mode & 0o777 == 0o600
    with store.connection() as db:
        history = db.execute("SELECT metadata FROM safe_runs").fetchone()[0]
    assert all(
        x not in history
        for x in (MARKER, "belowRows", "preview", rows[0]["record_token"])
    )
    restored = load()
    assert restored["restored"] and restored["plan"] == plan
    assert (
        call("Preview", plan=plan)["result"]["preview"] == preview["result"]["preview"]
    )


@pytest.mark.parametrize(
    ("fmt", "records"),
    [("CSV", 299758), ("STU3", 135137), ("DSTU2", 127589), ("C-CDA", 112)],
)
def test_supplied_safe_archive(fmt, records, tmp_path):
    path = directory() / ARCHIVES[fmt]
    if not path.is_file():
        pytest.skip(
            "Place the original Theme 1 ZIPs in PRAJNA_SAFE_DIR for acceptance testing"
        )
    raw = path.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    store = Store(tmp_path / "archive.sqlite3")
    s = {}

    def call(op, **params):
        return handle(store, dict(action="safe" + op, dataset=fingerprint, **params), s)

    result = call("Start", format=fmt, local=True)
    while "progress" in result:
        result = call("Next")
    info = result["source"]
    assert info["patients"] == 112 and info["records"] == records and not info["issues"]
    plan = result["plan"]
    plan["pseudonym"] = fmt in ("STU3", "DSTU2")
    preview = call("Preview", plan=plan)
    run = call("Commit", ticket=preview["ticket"])["run"]
    r = preview["result"]
    assert r["remaining"] and r["after"]["minimum"] >= plan["k"]

    def download(kind):
        return call("Export", format=kind, reviewed=True, run=run)

    data = download("csv")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    assert not set(reader.fieldnames) & set(DIRECT)
    assert len(list(reader)) == r["remaining"]
    report = PdfReader(io.BytesIO(download("pdf")))
    assert run in "".join(p.extract_text() for p in report.pages).replace("\n", "")
    if plan["pseudonym"]:
        entries = json.loads(download("fhir"))["entry"]
        patients = {
            e["fullUrl"] for e in entries if e["resource"]["resourceType"] == "Patient"
        }
        assert len(patients) == r["remaining"] and len(entries) > len(patients)
        link = "patient" if fmt == "DSTU2" else "subject"
        assert all(
            e["resource"][link]["reference"] in patients
            for e in entries
            if e["resource"]["resourceType"] == "Condition"
        )
    meta = json.loads(download("metadata"))
    assert meta["dataset"] == fingerprint and "preview" not in meta["assessment"]
    assert meta["outputs"]["csv"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint
