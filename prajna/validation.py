"""Validate untrusted uploads in memory before any project changes."""

import base64
import csv
import io
import json
import math
import re
import unicodedata
from pathlib import Path

from PIL import Image

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 50_000
MAX_FIELDS = 256
MAX_PIXELS = 16_000_000


class Invalid(ValueError):
    """Only these fixed messages should reach the UI."""


def label(value, limit=80):
    if not isinstance(value, str):
        raise Invalid("Enter a valid name.")
    value = unicodedata.normalize("NFC", value.strip())
    if not 0 < len(value) <= limit or any(
        unicodedata.category(c).startswith("C") for c in value
    ):
        raise Invalid(f"Use 1–{limit} characters without control characters.")
    return value


def decode(encoded):
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
        raise Invalid("Choose a file up to 5 MB.")
    try:
        return base64.b64decode(encoded, validate=True)
    except ValueError:
        raise Invalid("Upload incomplete. Please try again.") from None


def _csv(text):
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    headers = [s.strip().casefold() for s in next(reader, [])]
    if (
        not 1 <= len(headers) <= MAX_FIELDS
        or not all(headers)
        or len(set(headers)) != len(headers)
    ):
        raise Invalid("Provide 1–256 unique, non-empty CSV column names.")
    count = 0
    for row in reader:
        if not row:
            continue
        if len(row) != len(headers):
            raise Invalid("Each CSV row must match the header width.")
        count += 1
        if count > MAX_ROWS:
            raise Invalid("Import up to 50,000 rows at a time.")
    if not count:
        raise Invalid("Add at least one data row below the header.")
    return {"rows": count, "columns": len(headers)}


def _object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise Invalid("Remove duplicate JSON keys.")
    return record


def _json(text):
    rows = json.loads(text, object_pairs_hook=_object)
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise Invalid("Use a JSON object or an array of 1–50,000 records.")
    keys = set()
    for row in rows:
        if not isinstance(row, dict) or not row or not all(k.strip() for k in row):
            raise Invalid("Each JSON record needs named fields.")
        if any(
            isinstance(v, (list, dict)) or isinstance(v, float) and not math.isfinite(v)
            for v in row.values()
        ):
            raise Invalid("Use flat JSON records with finite values.")
        keys.update(row)
        if len(keys) > MAX_FIELDS:
            raise Invalid("Use up to 256 JSON fields.")
    return {"rows": len(rows), "columns": len(keys)}


def inspect_file(name, raw):
    name = label(name, 140)
    if re.search(r"[/\\:]", name) or name.startswith("."):
        raise Invalid("Choose a filename without path separators or a leading dot.")
    if not 0 < len(raw) <= MAX_BYTES:
        raise Invalid("Choose a non-empty file up to 5 MB.")
    kind = Path(name).suffix.lower()[1:]
    try:
        if kind in ("png", "jpg", "jpeg"):
            fmt = "PNG" if kind == "png" else "JPEG"
            with Image.open(io.BytesIO(raw), formats=[fmt]) as image:
                if image.width * image.height > MAX_PIXELS or getattr(
                    image, "is_animated", False
                ):
                    raise Invalid("Use a still image of at most 16 megapixels.")
                image.verify()
            with Image.open(io.BytesIO(raw), formats=[fmt]) as image:
                image.load()
                info = {"width": image.width, "height": image.height}
        elif kind in ("csv", "json", "txt"):
            text = raw.decode("utf-8-sig")
            if not text.strip() or re.search(r"[\x00-\x08\x0b\x0e-\x1f]", text):
                raise Invalid("Choose non-empty UTF-8 text without binary content.")
            info = {
                "csv": _csv,
                "json": _json,
                "txt": lambda s: {"characters": len(s)},
            }[kind](text)
        else:
            raise Invalid("Choose CSV, JSON, TXT, PNG or JPEG.")
    except Invalid:
        raise
    except Exception:  # noqa: BLE001 - redact arbitrary decoder errors
        # Parser exceptions may contain source text. Never log or forward them.
        raise Invalid(
            "File contents could not be validated. Check the format, extension and encoding."
        ) from None
    return name, kind.upper(), info
