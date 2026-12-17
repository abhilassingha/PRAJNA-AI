import base64
import io
import socket

import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont

from prajna.clinical import knowledge
from prajna.clinical.documents import Page, extract_pdf, ocr_available, passages
from prajna.clinical.model import encode, offsets
from prajna.store import Store
from prajna.validation import Invalid

FACT = "Hypertension treatment in the synthetic cohort included lifestyle changes and exercise."


def demo_pdf():
    doc = pymupdf.open()
    doc.set_metadata({"title": "Synthetic clinical handbook"})
    for text in [
        "Chapter 1: Respiratory care\nAsthma symptoms may include wheezing.",
        "",
        FACT,
    ]:
        doc.new_page().insert_text((60, 80), text)
    doc.set_toc(
        [[1, "Respiratory care", 1], [1, "Cardiology", 3], [2, "Management", 3]]
    )
    return doc.tobytes()


def upload(raw):
    return {
        "content": base64.b64encode(raw).decode(),
        "file": "guide.pdf",
        "authorised": True,
    }


def test_extract_blank_and_page_boundaries():
    title, pages = extract_pdf(demo_pdf())
    assert title == "Synthetic clinical handbook"
    assert [p.number for p in pages] == [1, 2, 3]
    assert not pages[1].text
    assert pages[2].text == FACT
    assert pages[2].chapter == "Cardiology" and pages[2].section == "Management"


def test_chunking_never_crosses_pages():
    text = "Chapter 2: Practice\nSection 2.1 Testing\n" + (
        "Synthetic test phrase. " * 190
    )
    chunks = list(
        passages([Page(3, text, "", "", False), Page(4, "Other page", "", "", False)])
    )
    assert len(chunks) > 4
    for c in chunks[:-1]:
        assert c.number == 3 and c.text in text and len(offsets(c.text)) <= 212
    assert chunks[1].section == "Section 2.1 Testing"
    assert chunks[-1].number == 4 and chunks[-1].text == "Other page"


@pytest.mark.parametrize("raw", [b"", b"not a pdf", b"%PDF-1.7 corrupt"])
def test_reject_corruption(raw):
    with pytest.raises(Invalid):
        extract_pdf(raw)


def test_empty_locked_and_unsupported(tmp_path):
    doc = pymupdf.open()
    doc.new_page()
    with pytest.raises(Invalid, match="No readable"):
        extract_pdf(doc.tobytes())
    with pytest.raises(Invalid, match="unlocked"):
        extract_pdf(
            doc.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="test", user_pw="test"
            )
        )
    store = Store(tmp_path / "db")
    for change in [{"file": "test.exe"}, {"authorised": False}, {"content": "*bad*"}]:
        with pytest.raises(Invalid):
            knowledge.prepare(store, {**upload(demo_pdf()), **change})
    assert store.snapshot()["documents"] == []


def test_english_scan(tmp_path):
    if not ocr_available():
        pytest.skip("English Tesseract not installed")
    img = Image.new("RGB", (1400, 500), "white")
    ImageDraw.Draw(img).text(
        (70, 140),
        "Synthetic medical handbook",
        fill="black",
        font=ImageFont.load_default(size=70),
    )
    f = io.BytesIO()
    img.save(f, format="PNG")
    doc = pymupdf.open()
    p = doc.new_page(width=700, height=250)
    p.insert_image(p.rect, stream=f.getvalue())
    doc.new_page()
    doc.new_page().insert_text((45, 75), "Printed page.")
    raw = doc.tobytes()
    _, pages = extract_pdf(raw, True)
    assert pages[0].ocr and "medical" in pages[0].text.lower()
    assert not pages[1].text and pages[2].number == 3 and not pages[2].ocr
    store = Store(tmp_path / "db")
    for enabled in (False, True):
        job = knowledge.prepare(store, {**upload(raw), "ocr": enabled})
        knowledge.index_batch(store, job)
        saved = store.snapshot()["documents"][0]
        assert saved["pages"] == 3 and saved["scanned"] == int(enabled)
        assert saved["skipped"] == (1 if enabled else 2)
        with store.connection() as db:
            indexed = [
                tuple(row)
                for row in db.execute(
                    "SELECT page,ocr FROM reference_passages ORDER BY ordinal"
                )
            ]
        assert indexed == ([(1, 1), (3, 0)] if enabled else [(3, 0)])
        knowledge.remove(store, job["id"])


def test_atomic_index_and_citations_offline(tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Network attempt during local inference")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    import numpy as np

    x = encode(["high blood pressure", "hypertension", "fractured wrist"])
    assert x.shape == (3, 384)
    assert np.allclose(np.linalg.norm(x, axis=1), 1)
    assert x[0] @ x[1] > x[0] @ x[2]
    store = Store(tmp_path / "workspace")
    raw = demo_pdf()
    job = knowledge.prepare(store, upload(raw))
    monkeypatch.setattr(knowledge, "BATCH", 1)
    assert knowledge.index_batch(store, job)["indexed"] == 1
    assert not store.snapshot()["documents"]
    assert knowledge.index_batch(store, job)["document"] == job["id"]
    store = Store(store.path)
    assert store.snapshot()["documents"][0]["skipped"] == 1
    result = knowledge.search(store, "How is high blood pressure managed?")
    assert result["answer"] == 0
    hit = result["hits"][0]
    assert hit["passage"] == FACT and hit["page"] == 3
    assert (
        hit["title"] == "Synthetic clinical handbook" and hit["section"] == "Management"
    )
    assert hit["passage"] in extract_pdf(raw)[1][hit["page"] - 1].text
    for query in [
        "What is the dose for hypertension?",
        "What causes a wrist fracture?",
        "What is the treatment for asthma?",
    ]:
        result = knowledge.search(store, query)
        assert result["answer"] is None and "sufficient evidence" in result["message"]
    with pytest.raises(Invalid, match="already"):
        knowledge.prepare(store, upload(raw))
    knowledge.remove(store, job["id"])
    assert knowledge.search(store, "high blood pressure")["hits"] == []


def test_answer_requires_a_single_supporting_sentence():
    keywords = knowledge.terms("How is asthma treated?")
    mixed = "Asthma is a respiratory condition. Hypertension treatment can include exercise."
    assert knowledge.matching_sentence(mixed, keywords) is None
    assert knowledge.matching_sentence("Asthma treatment", keywords) is None
    assert (
        knowledge.matching_sentence("Asthma treatment is not discussed.", keywords)
        is None
    )
    source = "Asthma treatment in the synthetic study included inhalers."
    assert knowledge.matching_sentence(mixed + " " + source, keywords) == source


def test_cold_offline_model(tmp_path):
    import os
    import subprocess
    import sys

    script = """
import base64, os, sys
from pathlib import Path
attempts=[]
def blocked(event, args):
    if event in ("socket.connect","socket.getaddrinfo","socket.gethostbyname","socket.sendto"):
        attempts.append(event)
        raise AssertionError("unexpected network access")
sys.addaudithook(blocked)
from prajna.clinical import knowledge
from prajna.clinical.model import encode
from prajna.store import Store
assert encode(["Synthetic text"]).shape==(1,384)
assert os.environ["HF_HUB_OFFLINE"]==os.environ["HF_HUB_DISABLE_TELEMETRY"]=="1"
pdf=Path("samples/reference-demo.pdf")
store=Store(Path(os.environ["HF_HOME"])/"offline.db")
job=knowledge.prepare(store,{"file":pdf.name,"authorised":True,"content":base64.b64encode(pdf.read_bytes()).decode()})
knowledge.index_batch(store,job)
result=knowledge.search(store,"How is high blood pressure managed?")
assert result["answer"]==0 and result["hits"][0]["page"]==3
assert not attempts, attempts
"""
    subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        env={
            **os.environ,
            "HF_HOME": str(tmp_path),
            "HF_HUB_OFFLINE": "0",
            "HF_HUB_DISABLE_TELEMETRY": "0",
        },
        timeout=90,
    )


def test_formatted_demo_extracts_sentence_without_page_furniture(tmp_path):
    from pathlib import Path

    pdf = Path(__file__).resolve().parents[1] / "samples/reference-demo.pdf"
    store = Store(tmp_path / "db")
    job = knowledge.prepare(store, upload(pdf.read_bytes()))
    knowledge.index_batch(store, job)
    result = knowledge.search(store, "How is high blood pressure managed?")
    assert result["answer"] == 0
    source = result["hits"][0]
    assert source["page"] == 3
    assert (
        source["excerpt"]
        == "Hypertension treatment in this synthetic cohort included lifestyle changes and exercise."
    )
    assert source["excerpt"] in source["passage"]
    assert (
        knowledge.search(store, "What dose is used for hypertension?")["answer"] is None
    )


def test_mid_sentence_windows_cannot_supply_a_truncated_answer(tmp_path):
    doc = pymupdf.open()
    text = (
        "Group one. " * 55
        + "There was no evidence that in the synthetic study of blood pressure "
        + "the hypertension treatment group " * 9
        + "included hypertension treatment with exercise."
    )
    assert doc.new_page().insert_textbox((40, 40, 520, 800), text) > 0
    store = Store(tmp_path / "db")
    job = knowledge.prepare(store, upload(doc.tobytes()))
    assert job["chunks"][-1].partial_start
    knowledge.index_batch(store, job)
    result = knowledge.search(store, "How is hypertension treated?")
    assert any("exercise." in h["passage"] for h in result["hits"])
    assert result["answer"] is None


@pytest.mark.parametrize(
    "damaged", [None, "model.safetensors", "tokenizer.json", "modules.json"]
)
def test_model_errors_do_not_load_or_download(tmp_path, monkeypatch, damaged):
    from unittest.mock import patch

    from prajna.clinical import model

    original = model.model_path()
    if damaged:
        for name in ("model.safetensors", *model.CONFIG_FILES):
            target = tmp_path / name
            target.parent.mkdir(exist_ok=True)
            if name == damaged:
                target.write_bytes(b"synthetic corruption")
            else:
                target.symlink_to(original / name)
    monkeypatch.setattr(model, "model_path", lambda: tmp_path if damaged else None)
    with patch(
        "socket.socket.connect", side_effect=AssertionError("unexpected network access")
    ) as connect:
        with pytest.raises(Invalid, match="checksum" if damaged else "Install"):
            model._load.__wrapped__()
        connect.assert_not_called()


def test_cancel_after_final_batch_preserves_previous_index(tmp_path, monkeypatch):
    from prajna.clinical.service import handle

    store = Store(tmp_path / "db")
    job = knowledge.prepare(store, upload(demo_pdf()))
    knowledge.index_batch(store, job)
    snapshot = store.snapshot()["documents"]
    monkeypatch.setattr(knowledge, "BATCH", 1)
    session = {}
    other = demo_pdf()
    # Ensure a distinct reference even when the PDF writer reuses the same ID.
    with pymupdf.open(stream=other, filetype="pdf") as doc:
        doc.set_metadata({"title": "Other handbook"})
        other = doc.tobytes()
    progress = handle(store, {"action": "indexReference", **upload(other)}, session)
    while progress["indexed"] < progress["total"]:
        progress = handle(store, {"action": "indexNext"}, session)
    assert handle(store, {"action": "cancelIndex"}, session) == {"cancelled": True}
    assert not session
    with pytest.raises(Invalid, match="expired"):
        handle(store, {"action": "indexNext"}, session)
    assert store.snapshot()["documents"] == snapshot
    with store.connection() as db:
        assert (
            db.execute("SELECT count(*) FROM reference_passages").fetchone()[0]
            == snapshot[0]["chunks"]
        )
    knowledge.remove(store, job["id"])
    with store.connection() as db:
        assert not db.execute("SELECT 1 FROM reference_passages").fetchall()


def test_outline_and_explicit_headings_do_not_mix_sections():
    pages = [
        Page(
            1,
            "Background.\nSection 1.2 Observations\nObservations here.",
            "First",
            "Introduction",
            False,
        ),
        Page(
            2,
            "More observations.\nChapter 2 Examples\nNext topic.",
            "First",
            "Introduction",
            False,
        ),
        Page(3, "New page.", "Third", "", False),
    ]
    assert [(p.number, p.chapter, p.section) for p in passages(pages)] == [
        (1, "First", "Introduction"),
        (1, "First", "Section 1.2 Observations"),
        (2, "First", "Section 1.2 Observations"),
        (2, "Chapter 2 Examples", ""),
        (3, "Third", ""),
    ]


def test_ambiguous_bookmarks_and_physical_page():
    doc = pymupdf.open()
    for text in ("", "Shared between two sections.", "Next page."):
        doc.new_page().insert_text((50, 65), text)
    doc.set_toc([[1, "Chapter One", 1], [2, "Part A", 2], [2, "Part B", 2]])
    _, pages = extract_pdf(doc.tobytes())
    assert [(p.number, p.chapter, p.section) for p in pages] == [
        (1, "Chapter One", ""),
        (2, "Chapter One", ""),
        (3, "Chapter One", "Part B"),
    ]


def test_citations_stay_with_source_across_reindex(tmp_path):
    store = Store(tmp_path / "db")
    sources = {}
    for title, page, detail in [("Book A", 2, "exercise"), ("Book B", 4, "walking")]:
        doc = pymupdf.open()
        doc.set_metadata({"title": title})
        for _ in range(page):
            doc.new_page()
        doc[-1].insert_text((40, 60), f"Hypertension treatment included {detail}.")
        doc.set_toc([[1, title + " chapter", page], [2, "Management", page]])
        raw = doc.tobytes()
        job = knowledge.prepare(store, upload(raw))
        knowledge.index_batch(store, job)
        sources[job["id"]] = (title, page, extract_pdf(raw)[1][-1].text)
    for _ in range(2):
        result = knowledge.search(store, "How is hypertension treated?")
        assert result["answer"] == 0
        assert {h["document"] for h in result["hits"]} == set(sources)
        for hit in result["hits"]:
            title, page, source = sources[hit["document"]]
            assert (hit["title"], hit["page"], hit["chapter"], hit["section"]) == (
                title,
                page,
                title + " chapter",
                "Management",
            )
            assert hit["passage"] == source and hit["excerpt"] in source
        removed = result["hits"][0]["document"]
        knowledge.remove(store, removed)
        del sources[removed]


def test_reject_invalid_uploads_and_ocr_unavailable(tmp_path, monkeypatch):
    from prajna.clinical import documents

    store = Store(tmp_path / "db")
    raw = demo_pdf()
    monkeypatch.setattr(documents, "ocr_available", lambda: False)
    for change in (
        {"ocr": True},
        {"file": "../demo.pdf"},
        {"file": "test\\bad.pdf"},
        {"authorised": "true"},
        {"content": "%bad"},
    ):
        with pytest.raises(Invalid):
            knowledge.prepare(store, {**upload(raw), **change})
    monkeypatch.setattr(documents, "MAX_PDF", len(raw) - 1)
    with pytest.raises(Invalid, match="30 MiB"):
        knowledge.prepare(store, upload(raw))
    assert store.snapshot()["documents"] == []


@pytest.mark.parametrize(
    "sentence",
    [
        "Hypertension treatment is unknown.",
        "Hypertension treatment is not documented.",
        "Hypertension treatment was not evaluated.",
        "No information on hypertension treatment was available.",
    ],
)
def test_explicit_missing_evidence_is_not_an_answer(sentence):
    assert (
        knowledge.matching_sentence(
            sentence, knowledge.terms("How is hypertension treated?")
        )
        is None
    )
