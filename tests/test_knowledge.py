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


def test_english_scan():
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
    _, pages = extract_pdf(doc.tobytes(), True)
    assert pages[0].ocr and "medical" in pages[0].text.lower()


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
import socket
def blocked(*a, **k):
    raise AssertionError("offline inference attempted a network connection")
socket.socket.connect=blocked
socket.getaddrinfo=blocked
from prajna.clinical.model import encode
assert encode(["Synthetic text"]).shape==(1,384)
"""
    subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        env={**os.environ, "HF_HOME": str(tmp_path)},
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
