"""In-memory decoding with bounded dimensions and allowlisted display metadata."""

import base64
import hashlib
import io
import math
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageStat

from prajna.validation import MAX_PIXELS, Invalid, label

CXR = "Chest X-ray"
MODALITIES = {
    CXR: ("DX", "CR"),
    "CT": ("CT",),
    "MRI": ("MR",),
    "Ultrasound": ("US",),
    "Histopathology": ("SM", "GM"),
}
LIMIT = 16 * 1024**2
# Decoded grayscale pixels of samples/chest-phantom.png, independent of filename.
PHANTOM_SHA256 = "a2009fe35b70bc7f6fb7ecb7428c1740dac5840c82f6ff2c506a97c8b58fbd4f"


def dimensions(w, h):
    if min(w, h) < 32 or max(w, h) > 8192 or w * h > MAX_PIXELS:
        raise Invalid(
            "Use a still image with sides of 32–8,192 pixels and at most 16 megapixels."
        )


def png(im):
    out = io.BytesIO()
    # Construct a fresh image so no EXIF, DICOM, ICC or text tags follow the preview.
    Image.fromarray(np.asarray(im)).save(out, format="PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def _dicom(raw, modality):
    import pydicom
    from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian

    if raw[128:132] != b"DICM":
        raise Invalid("A DICOM Part 10 file is required.")
    # Reject compressed (including deflated) transfer syntaxes before dataset decoding.
    from pydicom.filereader import _read_file_meta_info

    stream = io.BytesIO(raw)
    stream.seek(132)
    syntax = _read_file_meta_info(stream).TransferSyntaxUID
    if syntax not in (ExplicitVRLittleEndian, ImplicitVRLittleEndian):
        raise Invalid("Only uncompressed little-endian DICOM is supported.")
    tags = [
        "Rows",
        "Columns",
        "Modality",
        "ViewPosition",
        "BodyPartExamined",
        "PatientName",
        "PatientID",
        "PatientBirthDate",
        "PatientAddress",
        "PresentationIntentType",
        "VOILUTFunction",
        "ModalityLUTSequence",
        "VOILUTSequence",
        "BurnedInAnnotation",
        "NumberOfFrames",
        "SamplesPerPixel",
        "PixelRepresentation",
        "BitsAllocated",
        "BitsStored",
        "HighBit",
        "PhotometricInterpretation",
        "PixelData",
        "RescaleSlope",
        "RescaleIntercept",
        "WindowCenter",
        "WindowWidth",
    ]
    ds = pydicom.dcmread(io.BytesIO(raw), specific_tags=tags)
    if (
        ds.get("PatientName")
        or ds.get("PatientID")
        or ds.get("PatientBirthDate")
        or ds.get("PatientAddress")
        or ds.get("BurnedInAnnotation", "NO") != "NO"
    ):
        raise Invalid(
            "Identifying fields or unsafe annotation flag. Use a synthetic or de-identified image."
        )
    if ds.get("PresentationIntentType") == "FOR PROCESSING":
        raise Invalid("Use a presentation-ready DICOM image.")
    if (
        ds.get("VOILUTFunction", "LINEAR") != "LINEAR"
        or "ModalityLUTSequence" in ds
        or "VOILUTSequence" in ds
        or ("WindowCenter" in ds) != ("WindowWidth" in ds)
    ):
        raise Invalid(
            "Use a complete linear DICOM window or an image without lookup tables."
        )
    w, h = int(ds.Columns), int(ds.Rows)
    dimensions(w, h)
    if (
        int(ds.get("NumberOfFrames", 1)) != 1
        or ds.SamplesPerPixel != 1
        or ds.PhotometricInterpretation not in ("MONOCHROME1", "MONOCHROME2")
    ):
        raise Invalid("Use a single-frame monochrome DICOM.")
    if ds.get("Modality") not in MODALITIES[modality]:
        raise Invalid(
            "Missing or incompatible DICOM modality. Check the selected image type."
        )
    view = ds.get("ViewPosition", "")
    if modality == CXR and (
        view not in ("", "PA", "AP")
        or ds.get("BodyPartExamined", "") not in ("", "CHEST", "THORAX")
    ):
        raise Invalid("The classifier supports frontal chest radiographs only.")
    bits, stored = int(ds.BitsAllocated), int(ds.BitsStored)
    if (
        bits not in (8, 16)
        or not 1 <= stored <= bits
        or ds.HighBit != stored - 1
        or ds.PixelRepresentation not in (0, 1)
    ):
        raise Invalid("Unsupported DICOM pixel representation.")
    count = w * h * (bits // 8)
    if len(ds.PixelData) != count + (count % 2):
        raise Invalid("Incomplete or unexpected DICOM pixel data.")
    pixels = ds.pixel_array.astype(np.float32)
    slope = float(ds.get("RescaleSlope", 1))
    intercept = float(ds.get("RescaleIntercept", 0))
    pixels *= slope
    pixels += intercept
    if not slope or not np.isfinite(pixels).all():
        raise Invalid("Invalid DICOM rescale parameters.")
    low, high = float(pixels.min()), float(pixels.max())
    window = "Full range"
    if "WindowWidth" in ds and "WindowCenter" in ds:

        def first(tag):
            field = ds.data_element(tag)
            return float(field.value[0] if field.VM > 1 else field.value)

        center, width = first("WindowCenter"), first("WindowWidth")
        if not math.isfinite(width) or not math.isfinite(center) or width <= 1:
            raise Invalid("Unsupported DICOM window.")
        low, high = center - width / 2, center + width / 2 - 1
        window = "First linear window"
    pixels -= low
    pixels *= 255 / max(high - low, 1e-8)
    np.clip(pixels, 0, 255, out=pixels)
    if ds.PhotometricInterpretation == "MONOCHROME1":
        np.subtract(255, pixels, out=pixels)
    meta = {
        "modality": ds.Modality,
        "bits": stored,
        "photometric": ds.PhotometricInterpretation,
        "window": window,
    }
    if modality == CXR:
        meta["view"] = view or "Unspecified"
    return Image.fromarray(pixels.astype(np.uint8)), meta


def _raster(raw, fmt):
    with Image.open(io.BytesIO(raw), formats=[fmt]) as im:
        dimensions(*im.size)
        if getattr(im, "is_animated", False):
            raise Invalid("Animated or multi-frame images are unsupported.")
        im.verify()
    with Image.open(io.BytesIO(raw), formats=[fmt]) as im:
        im.load()
        img = ImageOps.exif_transpose(im)
        if img.mode.startswith("I;16"):
            img = Image.fromarray((np.asarray(img) / 257).astype(np.uint8))
        if "A" in img.getbands() or "transparency" in img.info:
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", img.size, "black")
            bg.paste(rgba, mask=rgba.getchannel("A"))
            return bg
        return img.convert("RGB")


def prepare(name, raw, modality):
    if not isinstance(modality, str) or modality not in MODALITIES:
        raise Invalid("Select an imaging modality.")
    name = label(name, 140)
    if any(c in name for c in "/\\:") or not 0 < len(raw) <= LIMIT:
        raise Invalid("Choose one non-empty image up to 16 MiB.")
    fmt = {
        ".png": "PNG",
        ".jpg": "JPEG",
        ".jpeg": "JPEG",
        ".dcm": "DICOM",
        ".dicom": "DICOM",
    }.get(Path(name).suffix.lower())
    if not fmt:
        raise Invalid("Choose a PNG, JPEG or DICOM file.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            if fmt == "DICOM":
                im, meta = _dicom(raw, modality)
            else:
                im, meta = _raster(raw, fmt), {}
    except Invalid:
        raise
    except Exception:  # noqa: BLE001 - redact untrusted decoder messages
        raise Invalid(
            "Invalid or unsupported image. Check the extension, encoding and pixel data."
        ) from None
    w, h = im.size
    side = min(w, h)
    left, top = w // 2 - side // 2, h // 2 - side // 2
    gray = im.convert("L")
    phantom = (w, h) == (576, 640) and hashlib.sha256(
        gray.tobytes()
    ).hexdigest() == PHANTOM_SHA256
    view = gray.crop((left, top, left + side, top + side)).resize(
        (224, 224), Image.Resampling.BILINEAR
    )
    im.thumbnail((1024, 1024))
    gray.thumbnail((1024, 1024))
    enhanced = ImageOps.autocontrast(gray, cutoff=1)
    stats = ImageStat.Stat(view)
    mean, sd = stats.mean[0], stats.stddev[0]
    notes = []
    if side < 224:
        notes.append("Low resolution. Resizing adds no detail.")
    if w != h and modality == CXR:
        notes.append("Square centre crop excludes image margins.")
    if sd < 25:
        notes.append("Low grayscale contrast.")
    if not 35 <= mean <= 220:
        notes.append("Very dark or bright input.")
    if sd < 2 and modality == CXR:
        notes.append("Insufficient intensity variation for scoring.")
    return {
        "format": fmt,
        "width": w,
        "height": h,
        "modality": "Synthetic phantom" if phantom else modality,
        "workflow": modality,
        "syntheticPhantom": phantom,
        "metadata": meta,
        "preview": png(im),
        "enhanced": png(enhanced),
        "crop": png(view),
        "mean": round(mean, 1),
        "contrast": round(sd, 1),
        "warnings": notes,
        "eligible": modality == CXR and sd >= 2,
    }, np.array(view)


def explain(pixels, activation, *, phantom=False):
    # Normalise positive support only, never paint arbitrary colour on a flat map.
    intensity = np.maximum(activation, 0)
    if float(np.ptp(intensity)) <= 1e-8:
        return {"heatmap": None, "overlay": None}
    intensity /= intensity.max()
    level = np.asarray(
        Image.fromarray(intensity).resize((224, 224), Image.Resampling.BILINEAR)
    )
    stops = [0, 0.35, 0.7, 1]
    colors = np.array([[14, 24, 49], [39, 113, 167], [232, 94, 52], [255, 229, 115]])
    heat = np.stack([np.interp(level, stops, c) for c in colors.T], axis=-1)
    alpha = 0.72 * level[:, :, None]
    overlay = (pixels[:, :, None] * (1 - alpha) + heat * alpha).astype(np.uint8)
    result = {
        "heatmap": png(heat.astype(np.uint8)),
        "overlay": png(overlay),
    }
    if phantom:
        # Label the standalone download outside the unmodified 224-pixel crop.
        labelled = Image.new("RGB", (224, 248), "#101827")
        labelled.paste(Image.fromarray(overlay))
        ImageDraw.Draw(labelled).text(
            (112, 236),
            "Synthetic phantom - demo only",
            fill="white",
            anchor="mm",
            font_size=13,
        )
        result["download"] = png(labelled)
    return result


def webp(raw, *, preview=True):
    """View-only figure decoding. No modality assumption or scoring tensor."""
    if (
        not 20 <= len(raw) <= LIMIT
        or raw[:4] != b"RIFF"
        or raw[8:12] != b"WEBP"
        or int.from_bytes(raw[4:8], "little") + 8 != len(raw)
    ):
        raise Invalid("Choose a complete WebP still up to 16 MiB.")
    # Pillow creates a libwebp canvas on open. Bound its dimensions first.
    kind = raw[12:16]
    if len(raw) < 30:
        raise Invalid("Truncated WebP header.")
    if kind == b"VP8X":
        if raw[20] & 2:
            raise Invalid("Animated images are unsupported.")
        dimensions(
            1 + int.from_bytes(raw[24:27], "little"),
            1 + int.from_bytes(raw[27:30], "little"),
        )
    elif kind == b"VP8L":
        bits = int.from_bytes(raw[21:25], "little")
        dimensions(1 + (bits & 16383), 1 + ((bits >> 14) & 16383))
    elif kind == b"VP8 ":
        dimensions(
            int.from_bytes(raw[26:28], "little") & 16383,
            int.from_bytes(raw[28:30], "little") & 16383,
        )
    else:
        raise Invalid("Unsupported WebP header.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            im = _raster(raw, "WEBP")
            result = {"width": im.width, "height": im.height, "format": "WebP"}
            if preview:
                im.thumbnail((1024, 1024))
                result["preview"] = png(im)
            return result
    except Invalid:
        raise
    except Exception:  # noqa: BLE001 - redact decoder exceptions
        raise Invalid("Unreadable or unsupported WebP image.") from None
