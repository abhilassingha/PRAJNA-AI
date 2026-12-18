"""Synthetic archives, confirmed and rejected links, real offline inference."""

import base64
import io
import json
import zipfile

import pytest
from PIL import Image

from prajna.understand import corpus, demo, reading, service
from prajna.validation import Invalid
from prajna.vision.images import webp


def picture(size=(80, 64), **kwargs):
    out = io.BytesIO()
    Image.new("RGB", size, "navy").save(out, "WEBP", **kwargs)
    return out.getvalue()


@pytest.mark.parametrize("lossless", [True, False])
def test_still_metadata_and_limits(lossless):
    raw = picture(lossless=lossless, xmp=b"private-annotation")
    info = webp(raw)
    png = base64.b64decode(info["preview"].split(",")[1])
    assert Image.open(io.BytesIO(png)).size == (80, 64)
    assert b"private-annotation" not in png
    assert "eligible" not in info
    for bad in (
        raw[:-1],
        b"bad",
        picture(size=(12, 12)),
        picture(save_all=True, append_images=[Image.new("RGB", (80, 64), "red")]),
    ):
        with pytest.raises(Invalid):
            webp(bad)


@pytest.mark.parametrize(
    "name", ["../a.webp", "/a.webp", "a\\b.webp", "D:/x.webp", "a/./b.webp"]
)
def test_unsafe_paths(tmp_path, name):
    path = tmp_path / "PMC4.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(name, picture())
    with pytest.raises(Invalid, match="Unsafe"):
        corpus.build(tmp_path / "index", [path], other=True)
    assert not (tmp_path / "index/CURRENT").exists()


def test_sample_and_atomic_import(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAJNA_DB", str(tmp_path / "tmp.sqlite"))
    demo.fixtures(tmp_path)
    paths = corpus.locate(tmp_path)
    root = service.base() / "local"
    before = corpus.sha(paths[0])
    with pytest.raises(Invalid, match="SHA-256"):
        corpus.build(root, paths)
    folder = corpus.build(root, paths, other=True)
    opened = service.handle({"mode": "local", "op": "open"})
    report = opened["report"]
    assert (
        report["images"] == 2
        and report["orphans"] is None
        and report["statuses"] == {"unresolved": 2}
    )
    assert report["no_mapping"] == report["missing_caption"] == 2
    assert report["archives"]["PMC3.zip"]["webp_entries"] == 4
    assert corpus.sha(paths[0]) == before
    with pytest.raises(Invalid, match="Index changed"):
        service.handle(dict(opened, op="read", release="stale"))
    with pytest.raises(Invalid, match="narratives"):
        service.handle(dict(opened, op="search", query="asthma"))
    with pytest.raises(Invalid, match="coverage"):
        corpus.build(root, paths, other=True, complete=True)
    paths[0].write_bytes(b"broken fixture")
    with pytest.raises(Invalid):
        corpus.build(root, paths, other=True)
    assert (root / "CURRENT").read_text() == folder.name
    with pytest.raises(Invalid):
        service.handle(dict(opened, op="image", id=1))


def test_case_rules():
    text = "No fever. If pneumonia develops, consider therapy. Possible asthma. He underwent appendectomy. He recovered."
    rows = reading.entities(text)
    assert [r["assertion"] for r in rows] == [
        "Negative",
        "Hypothetical",
        "Uncertain",
        "Historical",
    ]
    f = reading.form(text, rows)
    assert not f["diagnosis"] and f["treatment"][0]["value"] == "appendectomy"
    assert f["outcome"][0]["value"] == "recovered"
    for r in rows:
        assert text[r["start"] : r["end"]] == r["value"]


@pytest.mark.parametrize(
    "text",
    [
        "Her mother was diagnosed with asthma.",
        "If diagnosed with diabetes, reassess.",
        "No treatment: aspirin.",
        "Possible diagnosis: asthma.",
        "Outcome: not stated.",
    ],
)
def test_no_unsupported_field(text):
    assert not any(reading.form(text, reading.entities(text)).values())


def test_grouping_and_coverage(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAJNA_DB", str(tmp_path / "db"))
    demo.fixtures(tmp_path)
    cases = tmp_path / "cases.jsonl"
    rows = [json.loads(x) for x in cases.read_text().splitlines()]
    rows[1]["figures"][0]["reference"] = "Figure 22"
    rows[2]["figures"][0]["caption"] = ""
    rows[3]["article"] = "PMC99"
    rows[0]["figures"].append({"path": "missing.webp", "archive": "PMC4.zip"})
    cases.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with zipfile.ZipFile(tmp_path / "PMC4.zip", "w") as z:
        img = picture()
        z.writestr("PMC41_stem_with_parts_A_1_2.webp", img)
        z.writestr("other.webp", img)
        z.writestr("bad.webp", b"broken")
    folder = corpus.build(
        service.base() / "local",
        corpus.locate(tmp_path),
        cases=cases,
        per_folder=0,
        other=True,
        complete=True,
        batch=2,
    )
    report = json.loads((folder / "ingestion.json").read_text())
    assert report["orphans"] == 2 and report["unmatched_references"] == 1
    assert report["repeated_payloads"] == 1
    manifest = [
        json.loads(row) for row in (folder / "manifest.jsonl").read_text().splitlines()
    ]
    assert manifest[4]["figure"] == "stem_with_parts" and manifest[4]["panel"] == "A"
    assert manifest[0]["case_id"] == "airway" and all(
        not item["case_id"] for item in manifest[1:]
    )
    assert report["statuses"] == {
        "unverified": 3,
        "linked": 1,
        "orphan": 2,
        "invalid": 1,
    }
    state = service.handle({"mode": "local", "op": "open"})
    assert not service.handle(dict(state, op="image", id=2))["image"]["caption"]
    assert all(
        hit["id"] == "airway"
        for hit in service.handle(
            dict(state, op="search", query="abdominal pain", linked=True)
        )["hits"]
    )


def test_duplicate_or_incomplete_companion(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAJNA_DB", str(tmp_path / "db"))
    demo.fixtures(tmp_path)
    cases = tmp_path / "cases.jsonl"
    row = json.loads(cases.read_text().splitlines()[0])
    row["case_id"] = "other"
    with cases.open("a") as f:
        print(json.dumps(row), file=f)
    for limit, status in ((4, "unverified"), (5, "ambiguous")):
        path = corpus.build(
            service.base() / "local",
            corpus.locate(tmp_path),
            cases=cases,
            per_folder=0,
            case_limit=limit,
            other=True,
        )
        first = json.loads((path / "manifest.jsonl").read_text().splitlines()[0])
        assert first["status"] == status and not first["case_id"]


def test_offline_search_mapping_and_review(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAJNA_DB", str(tmp_path / "db"))
    state = service.handle({"mode": "demo", "op": "open"})
    for query, expected in zip(
        [
            "wheezing and difficulty breathing",
            "vomiting and abdominal pain",
            "high blood sugar with tiredness",
            "swollen painful knee",
        ],
        demo.EXAMPLES,
        strict=True,
    ):
        hit = service.handle(dict(state, op="search", query=query, linked=True))[
            "hits"
        ][0]
        key, text = expected
        assert hit["id"] == key and hit["passage"] == text[hit["start"] : hit["end"]]
        record = service.handle(dict(state, op="read", id=key))["record"]
        figure = service.handle(dict(state, op="image", id=hit["images"][0]))["image"]
        assert figure["case_id"] == key and figure["reference"] in text
        for item in record["export"]["item"]:
            for answer in item["answer"]:
                if answer["valueString"] != "Not stated":
                    assert (
                        answer["valueString"]
                        in answer["evidence"]
                        == text[answer["start"] : answer["end"]]
                    )
    edit = dict(record["entities"][0], value="made up", assertion="Hypothetical")
    service.handle(dict(state, op="save", id=key, edits=[edit]))
    saved = service.handle(dict(state, op="read", id=key))["record"]
    assert saved["reviewed"] and saved["entities"][0]["value"] == "joint pain"
    assert saved["entities"][0]["assertion"] == "Hypothetical"
    with pytest.raises(Invalid):
        service.handle(dict(state, op="save", id=key, edits=[dict(edit, end=10000)]))


def test_conflicting_figure_number():
    assert corpus.supported_reference("Fig. 2", "See Fig. 2.", "Figure 2. Sample.")
    assert not corpus.supported_reference("Figure 2", "See Figure 22.", "Sample")
    assert not corpus.supported_reference("Figure 2", "See Figure 2.1.", "Sample")
    assert not corpus.supported_reference(
        "Figure 2", "See Figure 2.", "Figure 3. Sample"
    )
    assert not corpus.supported_reference(
        "Figure 2", "See Figure 2.", "Figure 2A. Sample"
    )


def test_review_qualifier_and_non_treatment():
    text = "He received a diagnosis of asthma. He underwent CT. Treatment: salbutamol."
    rows = reading.entities(text)
    f = reading.form(text, rows)
    assert len(f["treatment"]) == 1 and f["treatment"][0]["value"] == "salbutamol"
    rows[-1]["assertion"] = "Hypothetical"
    assert not reading.form(text, rows)["treatment"]


def test_duplicate_path_outside_sample(tmp_path):
    path = tmp_path / "PMC3.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("PMC3_figure_A_1_2.webp", picture())
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr("PMC3_figure_A_1_2.webp", picture())
    folder = corpus.build(tmp_path / "index", [path], other=True, per_folder=1)
    assert (
        json.loads((folder / "manifest.jsonl").read_text())["status"]
        == "duplicate path"
    )
