import base64
import hashlib
import io
import json
import socket
import weakref
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    DigitalXRayImageStorageForPresentation,
    ExplicitVRLittleEndian,
    generate_uid,
)

from prajna.clinical import knowledge
from prajna.clinical import model as text_model
from prajna.store import Store
from prajna.validation import Invalid
from prajna.vision import images, model, service
from prajna.vision.install import convert

ROOT = Path(__file__).resolve().parents[1]
PHANTOM = (ROOT / "samples/chest-phantom.png").read_bytes()
BOOK = (ROOT / "samples/radiology-demo.pdf").read_bytes()


def encoded(raw):
    return base64.b64encode(raw).decode()


def fixture(fmt="PNG", size=(420, 290)):
    f = io.BytesIO()
    img = Image.new("RGB", size, "#72431a")
    img.save(f, fmt, comment=b"PRIVATE")
    return f.getvalue()


def dicom(**fields):
    meta = FileMetaDataset()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.MediaStorageSOPClassUID = DigitalXRayImageStorageForPresentation
    meta.MediaStorageSOPInstanceUID = generate_uid()
    ds = FileDataset(None, {}, file_meta=meta, preamble=bytes(128))
    ds.Modality = "DX"
    ds.ViewPosition = "AP"
    ds.BodyPartExamined = "CHEST"
    ds.Rows = ds.Columns = 64
    ds.BitsAllocated = 16
    ds.BitsStored = 12
    ds.HighBit = 11
    ds.PixelRepresentation = 0
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.InstitutionName = "PRIVATE"
    ds.PixelData = np.arange(4096, dtype="<u2").tobytes()
    for key, val in fields.items():
        setattr(ds, key, val)
    out = io.BytesIO()
    ds.save_as(out, enforce_file_format=True)
    return out.getvalue()


def read(png):
    data = base64.b64decode(png.split(",")[1])
    return Image.open(io.BytesIO(data))


@pytest.mark.parametrize(
    "name,raw",
    [
        ("x.png", b""),
        ("x.jpg", PHANTOM),
        ("x.png", PHANTOM[:300]),
        ("x.gif", PHANTOM),
        ("bad.dcm", b"PRIVATE"),
        ("x.png", fixture(size=(24, 30))),
        ("x.png", fixture(size=(8193, 32))),
        ("../x.png", PHANTOM),
    ],
)
def test_invalid_image(name, raw):
    with pytest.raises(Invalid) as e:
        images.prepare(name, raw, images.CXR)
    assert "PRIVATE" not in str(e.value)


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_flat_rasters_and_quality(fmt):
    info, pixels = images.prepare("a." + fmt, fixture(fmt), images.CXR)
    assert not info["syntheticPhantom"] and info["modality"] == images.CXR
    assert not info["eligible"] and info["warnings"]
    assert pixels.shape == (224, 224) and pixels.dtype == np.uint8
    assert read(info["preview"]).mode == "RGB"
    assert read(info["enhanced"]).mode == "L"
    assert read(info["preview"]).info == {}


def test_preprocessing_original_intact():
    raw = bytes(PHANTOM)
    info, pixels = images.prepare("x.png", raw, images.CXR)
    assert info["syntheticPhantom"] and info["modality"] == "Synthetic phantom"
    copy = io.BytesIO()
    Image.open(io.BytesIO(raw)).convert("RGB").save(copy, "PNG", compress_level=0)
    renamed, _ = images.prepare("renamed.png", copy.getvalue(), images.CXR)
    assert renamed["syntheticPhantom"]
    assert info["eligible"] and info["mean"] > 0 and info["contrast"] > 0
    assert np.array_equal(pixels, np.array(read(info["crop"])))
    assert not np.array_equal(
        np.array(read(info["preview"])), np.array(read(info["enhanced"]))
    )
    assert raw == (ROOT / "samples/chest-phantom.png").read_bytes()


def test_dicom_inversion_window_metadata(caplog):
    raw = dicom(
        PhotometricInterpretation="MONOCHROME1",
        WindowCenter=1024,
        WindowWidth=2048,
        BurnedInAnnotation="NO",
        AccessionNumber="PRIVATE",
        StudyDescription="PRIVATE",
    )
    info, pixels = images.prepare("demo.dcm", raw, images.CXR)
    assert info["metadata"] == {
        "bits": 12,
        "modality": "DX",
        "photometric": "MONOCHROME1",
        "window": "First linear window",
        "view": "AP",
    }
    assert pixels[0, 0] == 255 and pixels[-1, -1] == 0
    assert "PRIVATE" not in json.dumps(info)
    assert "PRIVATE" not in caplog.text
    for field in ("preview", "enhanced", "crop"):
        assert read(info[field]).info == {}
    ct, _ = images.prepare("demo.dicom", dicom(Modality="CT"), "CT")
    assert not ct["eligible"]


@pytest.mark.parametrize(
    "fields",
    [
        {"PatientID": "PRIVATE"},
        {"PatientName": "PRIVATE"},
        {"PatientBirthDate": "20000101"},
        {"PatientAddress": "PRIVATE"},
        {"PresentationIntentType": "FOR PROCESSING"},
        {"VOILUTFunction": "SIGMOID", "WindowWidth": 128, "WindowCenter": 64},
        {"WindowWidth": 256},
        {"BurnedInAnnotation": "YES"},
        {"NumberOfFrames": 2},
        {"ViewPosition": "LAT"},
        {"Modality": "MR"},
        {"BodyPartExamined": "HEAD"},
        {"PixelData": b"short"},
        {"Rows": 50000},
        {"BitsStored": 17},
    ],
)
def test_dicom_rejections(fields, caplog):
    with pytest.raises(Invalid) as e:
        images.prepare("a.dcm", dicom(**fields), images.CXR)
    assert "PRIVATE" not in str(e.value)
    assert "PRIVATE" not in caplog.text


@pytest.mark.parametrize("flag", [" YES", ["YES", "NO"]])
def test_ambiguous_dicom_annotation_flag(flag):
    with pytest.raises(Invalid, match="annotation flag"):
        images.prepare("a.dcm", dicom(BurnedInAnnotation=flag), images.CXR)


def test_reject_oversized_malformed_and_animated_uploads():
    with pytest.raises(Invalid, match="16 MiB"):
        service.source(
            None, {**prepare(), "content": "A" * (4 * ((images.LIMIT + 2) // 3) + 1)}
        )
    with pytest.raises(Invalid, match="Invalid image upload"):
        service.source(None, {**prepare(), "content": "!invalid!"})
    stream = io.BytesIO()
    Image.new("L", (64, 64)).save(
        stream, "PNG", save_all=True, append_images=[Image.new("L", (64, 64), 255)]
    )
    with pytest.raises(Invalid, match="Animated"):
        images.prepare("animation.png", stream.getvalue(), images.CXR)


def prepare(modality=images.CXR):
    return {
        "action": "visionPrepare",
        "file": "study.png",
        "modality": modality,
        "authorised": True,
        "content": encoded(PHANTOM),
    }


@pytest.mark.parametrize("mode", ["MRI", "CT", "Ultrasound", "Histopathology"])
def test_viewer_only_cannot_run(mode):
    session = {}
    frame = service.handle(None, prepare(mode), session)
    assert not frame["eligible"]
    with pytest.raises(Invalid):
        service.handle(None, {"action": "visionRun", "key": frame["key"]}, session)


def test_permissions_stale_key_and_saved_bytes(tmp_path):
    store = Store(tmp_path / "db")
    session = {}
    with pytest.raises(Invalid):
        service.handle(store, {**prepare(), "authorised": False}, session)
    store.execute(
        {
            "action": "upload",
            "name": "Images",
            "file": "case.png",
            "content": encoded(PHANTOM),
        }
    )
    key = store.snapshot()["datasets"][0]["id"]
    old = service.handle(
        store, {**prepare(), "id": key, "content": encoded(b"forged")}, session
    )
    assert old["digest"] == hashlib.sha256(PHANTOM).hexdigest()
    service.handle(store, prepare(), session)
    with pytest.raises(Invalid):
        service.handle(store, {"action": "visionRun", "key": old["key"]}, session)
    with store.connection() as db:
        assert db.execute("SELECT content FROM datasets").fetchone()[0] == PHANTOM


def test_missing_and_damaged_model(tmp_path, monkeypatch):
    file = tmp_path / "bad.safetensors"
    monkeypatch.setattr(model, "WEIGHTS", file)
    with pytest.raises(Invalid, match="missing"):
        model._load.__wrapped__()
    file.write_bytes(b"corrupt")
    with pytest.raises(Invalid, match="checksum"):
        model._load.__wrapped__()
    with pytest.raises(ValueError, match="SHA-256"):
        convert(b"not a trusted checkpoint")


def test_flat_maps_withheld():
    for v in [-1, 0, 1]:
        assert images.explain(None, np.full((7, 7), v)) == {
            "heatmap": None,
            "overlay": None,
        }


def test_real_model_repeatability_and_cam():
    import torch

    _, pixels = images.prepare("x.png", PHANTOM, images.CXR)
    scores, maps = model.infer(pixels)
    assert len(scores) == 18 and all(0 <= s <= 1 for s in scores.values())
    assert maps.shape == (18, 7, 7)
    assert scores == model.infer(pixels)[0]
    net = model._load()
    assert not net.training
    with torch.inference_mode():
        logits = net(
            torch.tensor(pixels).float()[None, None, :, :] / 255 * 2048 - 1024
        )[0]
        np.testing.assert_allclose(
            logits.numpy(), maps.mean((1, 2)) + net.classifier.bias.numpy(), atol=1e-5
        )
        np.testing.assert_allclose(
            list(scores.values()), logits.sigmoid().numpy(), atol=1e-6
        )
    # Synthetic regression anchor, not an accuracy statement.
    assert scores["Infiltration"] == pytest.approx(0.107975, abs=0.0001)
    img = images.explain(pixels, maps[2])
    assert read(img["heatmap"]).size == read(img["overlay"]).size == (224, 224)
    assert img["heatmap"] != img["overlay"]


def test_image_to_knowledge_offline_and_model_eviction(tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("unexpected network request")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    store = Store(tmp_path / "db")
    session = {}
    assert not service.references(store, "What is effusion?")["hits"]
    previous = weakref.ref(text_model._load())
    info = service.handle(store, prepare(), session)
    results = service.handle(
        store, {"action": "visionRun", "key": info["key"]}, session
    )
    assert previous() is None
    assert (
        read(results["map"]["download"]).crop((0, 0, 224, 224)).tobytes()
        == read(results["map"]["overlay"]).tobytes()
    )
    assert results["model"]["sha256"] == model.SHA256
    vision = weakref.ref(model._load())
    assert session["vision_frame"]["maps"].nbytes == 18 * 7 * 7 * 4
    job = knowledge.prepare(
        store, {"file": "demo.pdf", "content": encoded(BOOK), "authorised": True}
    )
    knowledge.index_batch(store, job)
    assert vision() is None
    pages = knowledge.extract_pdf(BOOK)[1]
    for finding, page in [("Effusion", 2), ("Atelectasis", 3), ("Lung opacity", 4)]:
        assert finding in results["scores"]
        output = service.handle(
            store,
            {"action": "visionSearch", "question": f"What is {finding.lower()}?"},
            session,
        )
        assert not output["message"]
        assert output["answer"] is None
        assert 1 <= len(output["hits"]) <= 3
        hit = output["hits"][0]
        assert hit["page"] == page and hit["title"] == "Radiology teaching cards"
        assert hit["chapter"] == "Chest radiography" and hit["section"]
        assert hit["passage"] in pages[page - 1].text and len(hit["passage"]) <= 420
    assert (
        service.references(store, "What is a wrist fracture?")["message"]
        == knowledge.INSUFFICIENT
    )
    # New maps use cached activations without loading another network.
    response = service.handle(
        store,
        {"action": "visionMap", "key": info["key"], "finding": "Effusion"},
        session,
    )
    assert response["overlay"] and vision() is None


def test_reference_excerpt_cap_and_provenance(monkeypatch):
    text = "A synthetic reference with a long passage. " * 20
    hits = [
        {"page": i, "title": "Example", "passage": text, "excerpt": None}
        for i in range(1, 6)
    ]
    monkeypatch.setattr(
        knowledge,
        "search",
        lambda *_: {"answer": None, "message": knowledge.INSUFFICIENT, "hits": hits},
    )
    result = service.references(None, "A question?")
    assert result["message"] == knowledge.INSUFFICIENT
    assert [h["page"] for h in result["hits"]] == [1, 2, 3]
    assert all(h["shortened"] and h["passage"] == text[:420] for h in result["hits"])
