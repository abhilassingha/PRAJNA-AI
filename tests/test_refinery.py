"""Synthetic examples only. Exercise the public replay protocol as well as individual operations."""

import base64
import csv
import hashlib
import io
import json
import sqlite3
from pathlib import Path

import pytest

from prajna.clinical import notes
from prajna.privacy.service import privacy_request
from prajna.refinery import cleaning, ml, service
from prajna.refinery.exports import table_bytes
from prajna.refinery.profile import load, profile
from prajna.refinery.statistics import outliers, readiness
from prajna.store import Store
from prajna.validation import Invalid
from prajna.vision import service as vision

SAMPLES = Path(__file__).parents[1] / "samples"
DEMO = (SAMPLES / "refinery-demo.csv").read_bytes()
SETTINGS = {
    "target": "outcome",
    "numeric": ["weight_kg"],
    "categorical": ["site"],
    "scale": True,
    "impute": "Median",
    "percent": 25,
    "seed": 19,
    "split": "Group",
    "group": "subject_id",
}


def test_profile():
    data = load(
        "v.csv",
        b"x,y,marker,date,z\n1,1,NA,01/02/2020,\n2,2,N/A,2023-02-29,\n3,3,unknown,2024-02-29,\n4,4,not recorded,,\n",
    )
    p = profile(data)
    assert (p["rows"], p["width"], p["missing"]) == (4, 5, 5)
    x, y, m, d, z = p["columns"]
    assert x["distribution"] == pytest.approx(
        {
            "mean": 2.5,
            "median": 2.5,
            "minimum": 1,
            "maximum": 4,
            "sd": 1.25**0.5,
            "q1": 1.75,
            "q3": 3.25,
            "iqr": 1.5,
        }
    )
    assert y["duplicateOf"] == "x"
    assert (m["markers"], m["missing"], m["unique"]) == (4, 0, 4)
    assert d["dates"] == {"valid": 2, "ambiguous": 1, "invalid": 1}
    assert d["missingPercent"] == 25 and z["type"] == "Empty"


def test_json_sparse_and_edge_categories():
    p = profile(
        load(
            "v.json",
            b'[{"a":null,"code":"001"},{"a":"  ","code":"001"},{"code":"001"},{"a":false,"code":"a,b"}]',
        )
    )
    assert p["duplicates"] == 2
    assert p["columns"][0]["missing"] == 3
    assert p["columns"][1]["frequencies"] == [["001", 3], ["a,b", 1]]
    c = profile({"label": ["a"] * 19 + [" A "], "other": list(range(20))})["columns"]
    assert {"Near constant", "Case or spacing variants"} <= set(c[0]["flags"])
    assert "High cardinality" in c[1]["flags"]


@pytest.mark.parametrize(
    "name,raw",
    [
        ("x.csv", b"x,x\na,b"),
        ("x.csv", b"x,y\n1"),
        ("x.csv", b"x\n"),
        ("x.csv", b'x\n"secret'),
        ("x.json", b'{"x":[] }'),
        ("x.json", b'{"x":1,"x":2}'),
        ("x.json", b'{"x":1,"X":2}'),
        ("x.json", b'{"x":NaN}'),
        ("x.json", b"[]"),
        ("../x.csv", DEMO),
        ("x.csv", b"\xff"),
    ],
)
def test_validation(name, raw):
    with pytest.raises(Invalid):
        load(name, raw)


@pytest.mark.parametrize(
    "op,kwargs,expected",
    [
        ("Mean", {}, 3),
        ("Median", {}, 2),
        ("Numeric constant", {"value": "0"}, 0),
        ("Text constant", {"value": "NA"}, "NA"),
        ("Mode", {}, "2"),
    ],
)
def test_fills(op, kwargs, expected):
    d = {"x": ["1", "2", "2", "7", None]}
    result, info = cleaning.apply(d, dict(op=op, column="x", **kwargs))
    assert result["x"][-1] == expected and info["rows"] == info["columns"] == 1
    assert d["x"][-1] is None and info["examples"][0]["row"] == 5


@pytest.mark.parametrize(
    "op,kwargs,values,expected",
    [
        ("Drop missing", {}, ["1", None], ["1"]),
        ("Trim spaces", {}, ["  a   b "], ["a b"]),
        ("Lowercase", {}, ["NA"], ["na"]),
        ("Uppercase", {}, ["ß"], ["SS"]),
        ("Convert", {"type": "Integer"}, ["1", None], [1, None]),
        ("Convert", {"type": "Boolean"}, ["false", "TRUE"], [False, True]),
        ("Convert", {"type": "Number"}, ["1.25"], [1.25]),
        ("Filter", {"operator": "≥", "value": "2"}, ["1", "2", "3", None], ["2", "3"]),
        ("Filter", {"operator": "Contains", "value": "A"}, ["Ab", "a"], ["Ab"]),
        ("Date / time", {"format": "Day first"}, ["19/03/2024"], ["2024-03-19"]),
        (
            "Date / time",
            {"format": "ISO timestamp"},
            ["2024-01-02 12:45Z"],
            ["2024-01-02T12:45:00+00:00"],
        ),
        (
            "Exclude invalid dates",
            {"format": "ISO date"},
            ["2024-02-29", "2023-02-29", None],
            ["2024-02-29", None],
        ),
        ("Exclude invalid numbers", {}, ["1", "unknown", None], ["1", None]),
        ("Multiply", {"value": "2"}, ["2"], [4]),
        ("Add", {"value": "-5"}, ["2"], [-3]),
        ("Units", {"name": "converted", "rule": "kg → g"}, ["1.5"], [1500]),
        ("Units", {"name": "converted", "rule": "°C → °F"}, ["0", "100"], [32, 212]),
    ],
)
def test_operations(op, kwargs, values, expected):
    result, info = cleaning.apply({"x": values}, dict(op=op, column="x", **kwargs))
    assert (
        result["converted" if op == "Units" else "x"] == expected and info["examples"]
    )


@pytest.mark.parametrize(
    "op,kwargs,values",
    [
        ("Drop column", {}, ["a"]),
        ("Mean", {}, [None]),
        ("Mode", {}, ["a", "b", None]),
        ("Convert", {"type": "Integer"}, ["1.2"]),
        ("Convert", {"type": "Boolean"}, ["yes"]),
        ("Convert", {"type": "Number"}, ["NaN"]),
        ("Date / time", {"format": "ISO date"}, ["2021-02-29"]),
        ("Filter", {"operator": "=", "value": "bad"}, ["a"]),
        ("Units", {"name": "converted", "rule": "kg → mL"}, ["3"]),
        ("Rename", {"name": "  "}, ["x"]),
        ("Uppercase", {"extra": "secret"}, ["x"]),
        ("eval", {}, ["x"]),
        ("Log", {"name": "logx"}, ["0"]),
        ("Standardise", {"name": "std"}, ["5", "5"]),
        ("Ratio", {"name": "r", "other": "x"}, ["0"]),
        ("One-hot", {"name": "encoded", "levels": "a"}, ["a", "b"]),
    ],
)
def test_bad_steps(op, kwargs, values):
    with pytest.raises(Invalid):
        cleaning.apply({"x": values}, dict(op=op, column="x", **kwargs))


def test_mapping_ambiguity_and_unmapped():
    d = {"x": ["F", "U", "M", None]}
    args = {
        "column": "x",
        "pairs": "F => Category 1\nU => Category 2\nU => Other",
        "authority": "Study book",
        "version": "1",
    }
    result, info = cleaning.apply(d, dict(op="Map", **args))
    assert result["x"] == ["Category 1", "U", "M", None]
    assert info["reviewRows"] == 2 and info["review"] == [
        ["Ambiguous", "U", 1],
        ["Unmapped", "M", 1],
    ]
    assert cleaning.apply(d, dict(op="Group", name="g", **args))[0]["g"] == result["x"]


@pytest.mark.parametrize(
    "method,threshold", [("IQR", "1.5"), ("Z-score", "2"), ("Modified Z", "3.5")]
)
def test_outlier_review(method, threshold):
    v = [1, 2, 3, 4, 5, 90, None]
    summary, flagged = outliers(v, method, threshold)
    assert flagged == {5} and sum(summary["bins"]) == 6 and v[5] == 90
    assert cleaning.apply(
        {"x": v},
        {
            "op": "Exclude outliers",
            "column": "x",
            "method": method,
            "threshold": threshold,
        },
    )[0]["x"] == [1, 2, 3, 4, 5, None]


def test_zero_spread():
    for method in ("Modified Z", "Z-score"):
        with pytest.raises(Invalid):
            outliers([2, 2, 2], method, 2)
    with pytest.raises(Invalid):
        outliers([None], "IQR", -1)


@pytest.mark.parametrize(
    "op,kwargs,expected",
    [
        ("Difference", {"other": "y"}, [2, None]),
        ("Ratio", {"other": "y"}, [2, None]),
        ("Product", {"other": "y"}, [8, None]),
        ("Sum", {"other": "y"}, [6, None]),
        ("Indicator", {"value": "4"}, [1, None]),
        ("Log", {}, [pytest.approx(1.38629436), None]),
        ("Ordinal", {"levels": "2\n4"}, [1, None]),
    ],
)
def test_features(op, kwargs, expected):
    d = {"x": ["4", None], "y": ["2", "1"]}
    out, meta = cleaning.apply(d, dict(column="x", op=op, name="result", **kwargs))
    assert (
        out["result"] == expected
        and meta["outputs"] == ["result"]
        and "result" not in d
    )


def test_derived_features():
    def derive(op, x, **params):
        return cleaning.apply({"x": x}, dict(column="x", name="f", op=op, **params))[0]

    assert derive("Standardise", [1, 3])["f"] == [-1, 1]
    assert derive("Year", ["2024-02-29"], format="ISO date")["f"] == [2024]
    assert derive("One-hot", ["b", "a", None], levels="a\nb")["f_2"] == [1, 0, None]


def test_readiness():
    d = {
        "subject_id": ["1"] * 6,
        "x": [1, 2, 3, 4, 5, 6],
        "y": [6, 5, 4, 3, 2, 1],
        "post_outcome": [1] * 6,
        "outcome": ["a"] * 4 + ["b", None],
    }
    c = readiness(d, profile(d), "outcome", "subject_id")
    assert c["distribution"]["missing"] == 1 and c["repeated"] == {"subject_id": 5}
    assert (
        c["correlations"] == [["x", "y", -1.0, 6]] and "post_outcome" in c["suspects"]
    )
    for token in (
        "Small sample",
        "stratification",
        "imbalance",
        "Missing target",
        "leakage",
    ):
        assert token in str(c["warnings"])
    assert "Constant" in str(readiness(d, profile(d), "post_outcome")["warnings"])


@pytest.mark.parametrize(
    "change",
    [
        {"target": ""},
        {"numeric": ["outcome"]},
        {"numeric": ["subject_id"]},
        {"percent": 100},
        {"seed": True},
        {"categorical": ["weight_kg"]},
        {"group": ""},
        {"numeric": [], "categorical": []},
    ],
)
def test_bad_ml(change):
    with pytest.raises(Invalid):
        ml.prepare(load("v.csv", DEMO), {**SETTINGS, **change})


def test_grouped_split_and_reproducibility():
    d = load("v.csv", DEMO)
    a, b = ml.partition(d, SETTINGS)
    assert not {d["subject_id"][i] for i in a} & {d["subject_id"][i] for i in b}
    assert sorted(a + b) == list(range(len(d["outcome"])))
    assert ml.prepare(d, SETTINGS) == ml.prepare(d, SETTINGS)
    assert "subject_id" not in ml.prepare(d, SETTINGS)[0]["train"]


def test_stratification():
    s = dict(SETTINGS, split="Stratified", group="")
    d = load("v.csv", DEMO)
    a, b = ml.partition(d, s)
    assert len(b) == 3
    for i in (a, b):
        assert {d["outcome"][j] for j in i} == {"A", "B"}
    d["outcome"][0] = "rare"
    with pytest.raises(Invalid, match="stratification"):
        ml.partition(d, s)


def test_train_only():
    d = load("v.csv", DEMO)
    s = dict(SETTINGS, group="", split="Random", impute="Mean")
    train, test = ml.partition(d, s)
    first = ml.prepare(d, s)
    for i in test:
        d["weight_kg"][i] = "999999"
        d["site"][i] = "Only in holdout"
    parts, config, info = ml.prepare(d, s)
    assert config == first[1] and parts["train"] == first[0]["train"]
    assert info["unseen"]["site"] == len(test)
    assert all(not any(v) for k, v in parts["test"].items() if k.startswith("site__"))
    assert (
        ml.transform(d, train, json.loads(json.dumps(config))["models"])[0]["weight_kg"]
        == parts["train"]["weight_kg"]
    )


def upload(store, name, raw):
    project = store.execute(
        {
            "action": "upload",
            "file": name,
            "name": "Study " + name,
            "content": base64.b64encode(raw).decode(),
        }
    )
    return project, store.snapshot()["datasets"][0]["id"]


class Pipeline:
    def __init__(self, store, key):
        self.store = store
        self.key = key
        self.session = {}
        self.rev = 0

    def call(self, action, **kw):
        return service.handle(
            self.store,
            dict(id=self.key, action="ref" + action, revision=self.rev, **kw),
            self.session,
        )

    def step(self, spec, **kw):
        ticket = self.call("Preview", spec=spec, **kw)["ticket"]
        result = self.call("Apply", ticket=ticket, confirmed=True)
        self.rev += 1
        return result

    def export(self, kind, fields=None):
        return self.call("Export", format=kind, fields=fields, confirmed=True)


@pytest.fixture
def pipeline(tmp_path):
    store = Store(tmp_path / "test.sqlite3")
    return Pipeline(store, upload(store, "demo.csv", DEMO)[1])


def test_replay_exports_and_source_bytes(pipeline):
    a = pipeline
    a.step({"op": "Deduplicate"})
    a.step(
        {
            "op": "Map",
            "column": "site",
            "pairs": "SOUTH => South",
            "authority": "Study",
            "version": "2",
        }
    )
    a.step(
        {"op": "Ratio", "column": "weight_kg", "other": "height_cm", "name": "ratio"}
    )
    result = a.step({"op": "Prepare", "settings": SETTINGS})
    assert result["split"] and result["steps"] == 4
    a.store = Store(a.store.path)
    assert result == a.call("Open")
    for kind in (
        "history",
        "features",
        "preprocessing",
        "profile",
        "readiness",
        "dictionary",
    ):
        obj = json.loads(a.export(kind))
        assert obj["metadata"] == result["metadata"]
        assert a.key not in str(obj)
        if kind == "features":
            item = obj[kind][0]
            assert (
                item["created"]
                and item["reviewed"]
                and item["inputs"] == ["weight_kg", "height_cm"]
            )
        if kind == "dictionary":
            assert obj[kind][0]["spec"]["version"] == "2"
    train = a.export("train")
    assert (
        train == a.export("train")
        and b"subject_id" not in train
        and b"S01" not in train
    )
    assert (
        len(list(csv.reader(io.StringIO(a.export("test").decode("utf-8-sig")))))
        == 1 + result["split"]["test"]
    )
    assert len(json.loads(a.export("clean-json", ["age", "ratio"]))) == 11
    assert a.export("clean-csv", ["age"]).decode("utf-8-sig").startswith('"age"')
    assert a.step({"op": "Undo"})["split"] is None
    with pytest.raises(Invalid):
        a.export("train")
    with a.store.connection() as db:
        assert db.execute("select content from datasets").fetchone()[0] == DEMO
        assert not db.execute("pragma foreign_key_check").fetchall()
    a.store.execute({"action": "deleteFile", "id": a.key})
    assert not a.store.snapshot()["refinery"]


def test_revision_preview_and_rollback(pipeline, monkeypatch):
    p = pipeline
    t = p.call("Preview", spec={"op": "Deduplicate"})
    assert p.call("Open")["steps"] == 0
    with pytest.raises(Invalid):
        p.call("Apply", ticket=t["ticket"], confirmed=False)
    with pytest.raises(Invalid):
        p.call("Apply", ticket=t["ticket"], confirmed=True)
    with monkeypatch.context() as m:

        def fail(*_):
            raise Invalid("Synthetic rollback")

        m.setattr(service, "profile", fail)
        with pytest.raises(Invalid, match="rollback"):
            p.step({"op": "Deduplicate"})
    assert not p.store.snapshot()["refinery"]
    other = Pipeline(p.store, p.key)
    ticket = other.call("Preview", spec={"op": "Deduplicate"})["ticket"]
    p.step({"op": "Deduplicate"})
    with pytest.raises(Invalid, match="history changed"):
        other.call("Apply", ticket=ticket, confirmed=True)


def test_no_identifier_or_target_derivatives(pipeline):
    p = pipeline
    p.step({"op": "Rename", "column": "subject_id", "name": "alias"})
    with pytest.raises(Invalid):
        p.export("clean-json", ["alias"])
    p.step({"op": "Indicator", "column": "outcome", "value": "A", "name": "future"})
    with pytest.raises(Invalid, match="derivatives"):
        p.step(
            {
                "op": "Prepare",
                "settings": dict(SETTINGS, numeric=["future"], group="alias"),
            }
        )
    p.step({"op": "Assess", "settings": {"target": "outcome", "group": "alias"}})
    with pytest.raises(Invalid, match="target"):
        p.step({"op": "Indicator", "column": "outcome", "value": "A", "name": "second"})
    with pytest.raises(Invalid):
        p.call("Export", format="history", confirmed=False)


def test_no_global_fitting(pipeline):
    pipeline.step({"op": "Mean", "column": "weight_kg"})
    with pytest.raises(Invalid, match="training-only"):
        pipeline.step({"op": "Prepare", "settings": SETTINGS})


def test_formula_guard():
    values = {"=head": ["@formula", " -cmd", "-3", "a,b", None]}
    assert list(
        csv.reader(
            io.StringIO(table_bytes(values, ["=head"], "csv").decode("utf-8-sig"))
        )
    ) == [["'=head"], ["'@formula"], ["' -cmd"], ["-3"], ["a,b"], [""]]


def test_existing_schema_migration(tmp_path):
    dbfile = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(dbfile) as db:
        db.executescript("""CREATE TABLE projects(id TEXT PRIMARY KEY,name TEXT,canonical TEXT,created TEXT);
        CREATE TABLE datasets(id TEXT PRIMARY KEY,project TEXT REFERENCES projects ON DELETE CASCADE,name TEXT,kind TEXT,info TEXT,size INTEGER,digest TEXT,content BLOB,created TEXT);
        INSERT INTO projects VALUES('p','Study','study','old');""")
        db.execute(
            "INSERT INTO datasets VALUES('d','p','v.csv','CSV','{}',1,?,?,'old')",
            (hashlib.sha256(DEMO).hexdigest(), DEMO),
        )
    p = Pipeline(Store(dbfile), "d")
    p.step({"op": "Deduplicate"})
    assert Pipeline(Store(dbfile), "d").call("Open")["steps"] == 1
    with p.store.connection() as db:
        assert db.execute("select content from datasets").fetchone()[0] == DEMO


def test_cross_clinical_and_privacy(pipeline):
    p = pipeline
    store = p.store
    _, note = upload(store, "clinical.txt", b"No cough. Synthetic detail.")
    with pytest.raises(Invalid):
        p.call("Transfer", engine="Clinical", source=note, confirmed=True)
    notes.note_request(
        store,
        {
            "action": "saveReview",
            "id": note,
            "annotations": [
                {"start": 3, "end": 8, "category": "Symptom", "assertion": "Negative"}
            ],
        },
    )
    stamp = store.snapshot()["reviews"][0]["updated"]
    key = p.call(
        "Transfer", engine="Clinical", source=note, stamp=stamp, confirmed=True
    )["dataset"]
    tab = Pipeline(store, key)
    assert json.loads(tab.export("clean-json", ["value", "assertion"])) == [
        {"value": "cough", "assertion": "Negative"}
    ]
    with store.connection() as db:
        assert (
            b"Synthetic detail"
            not in db.execute(
                "select content from datasets where id=?", (key,)
            ).fetchone()[0]
        )
    plan = {
        "k": 2,
        "suppress": False,
        "pseudonym": True,
        "rules": [
            {
                "role": "Direct" if i == 0 else "Quasi",
                "method": "Remove" if i == 0 else "Keep",
                "width": 10,
                "rare": 0,
            }
            for i in range(7)
        ],
    }
    privacy_request(store, {"action": "protect", "id": p.key, "plan": plan})
    stamp = store.snapshot()["runs"][0]["created"]
    args = {"engine": "Privacy", "source": p.key, "stamp": stamp}
    with pytest.raises(Invalid):
        p.call("Transfer", **args, confirmed=False)
    with pytest.raises(Invalid):
        p.call("Transfer", **dict(args, stamp="old"), confirmed=True)
    key = p.call("Transfer", **args, confirmed=True)["dataset"]
    report = Pipeline(store, key).call("Open")
    assert "Pseudonymised" in report["metadata"]["status"]
    assert "record_token" in report["blocked"] and "subject_id" not in str(report)
    with pytest.raises(Invalid):
        p.call("Transfer", **args, confirmed=True)


def test_vision_snapshot(pipeline):
    p = pipeline
    store = p.store
    args = {
        "engine": "Vision",
        "source": "forged",
        "project": store.snapshot()["projects"][0]["id"],
        "confirmed": True,
    }
    with pytest.raises(Invalid):
        p.call("Transfer", **args)
    info = vision.handle(
        store,
        {
            "action": "visionPrepare",
            "content": base64.b64encode(
                (SAMPLES / "chest-phantom.png").read_bytes()
            ).decode(),
            "file": "a.png",
            "modality": "Chest X-ray",
            "authorised": True,
        },
        p.session,
    )
    vision.handle(store, {"action": "visionRun", "key": info["key"]}, p.session)
    args["source"] = info["key"]
    key = p.call("Transfer", **args)["dataset"]
    result = Pipeline(store, key).call("Open")
    assert "Uncalibrated" in result["metadata"]["status"]
    assert (
        sum(c["name"].startswith("score_") for c in result["profile"]["columns"]) == 18
    )
    assert "data:image" not in str(result)


def test_knowledge_provenance(pipeline):
    p = pipeline
    with p.store.connection() as db:
        db.execute(
            "INSERT INTO reference_documents VALUES('ref','Demo glossary','a.pdf','digest',2,0,0,1,'v','old')"
        )
        db.execute(
            "INSERT INTO reference_passages VALUES('ref',0,2,'Section','Terms',0,0,'Synthetic term',?)",
            (b"",),
        )
    assert p.call("Reference", document="ref", page=2)["excerpt"] == "Synthetic term"
    spec = {
        "op": "Map",
        "column": "site",
        "pairs": "SOUTH => South",
        "authority": "Lab",
        "version": "2",
    }
    with pytest.raises(Invalid):
        p.step(spec, document="ref", page=1)
    p.step(spec, document="ref", page=2)
    ref = json.loads(p.export("dictionary"))["dictionary"][0]["reference"]
    assert ref == {"title": "Demo glossary", "sha256": "digest", "page": 2}


def test_duplicate_identifier_protected_after_drop(tmp_path):
    s = Store(tmp_path / "id.sqlite3")
    p = Pipeline(s, upload(s, "v.csv", b"patient_id,alias,value\nA,A,2\nB,B,3")[1])
    report = p.step({"op": "Drop column", "column": "patient_id"})
    assert report["blocked"] == ["alias"]
    assert not report["profile"]["columns"][0]["frequencies"]
    with pytest.raises(Invalid):
        p.export("clean-json", ["alias"])


def test_changed_bytes_abort_replay(pipeline):
    p = pipeline
    t = p.call("Preview", spec={"op": "Deduplicate"})
    with p.store.connection() as db:
        db.execute("update datasets set content=?", (b"x\ny",))
    with pytest.raises(Invalid, match="checksum"):
        p.call("Apply", confirmed=True, ticket=t["ticket"])
    assert not p.store.snapshot()["refinery"]
