"""Scoped research artifacts. Never serialise session state or database records."""

import csv
import io
import json

from prajna.privacy.service import spreadsheet

from .cleaning import MAPPING
from .features import FEATURES
from .profile import require, size

FORMATS = {
    "clean-csv": "csv",
    "clean-json": "json",
    "train": "csv",
    "test": "csv",
    "profile": "json",
    "history": "json",
    "dictionary": "json",
    "features": "json",
    "preprocessing": "json",
    "readiness": "json",
}


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def table_bytes(data, fields, fmt):
    require(
        isinstance(fields, list)
        and fields
        and all(isinstance(k, str) and k in data for k in fields)
        and len(set(fields)) == len(fields),
        "Select the columns to export explicitly.",
    )
    rows = zip(*(data[n] for n in fields))
    stream = io.BytesIO()
    if fmt == "json":
        require(
            size(data) * sum(len(encode(n)) for n in fields) < 48 * 1024**2,
            "Choose fewer columns or CSV.",
        )
        stream.write(b"[")
        for i, row in enumerate(rows):
            if i:
                stream.write(b",")
            stream.write(encode(dict(zip(fields, row, strict=True))))
            require(stream.tell() <= 48 * 1024**2, "Export exceeds 48 MiB.")
        stream.write(b"]")
    else:
        output = io.TextIOWrapper(
            stream, encoding="utf-8-sig", newline="", write_through=True
        )
        writer = csv.writer(output, quoting=csv.QUOTE_ALL)
        writer.writerow(map(spreadsheet, fields))
        for row in rows:
            writer.writerow(
                "" if v is None else spreadsheet(v) if isinstance(v, str) else v
                for v in row
            )
            require(stream.tell() <= 48 * 1024**2, "Export exceeds 48 MiB.")
        output.detach()
    return stream.getvalue()


def download(cmd, data, report, blocked, history, active, prepared):
    kind = cmd.get("format")
    require(
        cmd.get("confirmed") is True and isinstance(kind, str) and kind in FORMATS,
        "Review disclosure risks before export.",
    )
    if kind.startswith("clean-"):
        fields = cmd.get("fields")
        require(
            isinstance(fields, list)
            and all(isinstance(n, str) and n not in blocked for n in fields),
            "Exclude possible identifiers and their derivatives.",
        )
        return table_bytes(data, fields, FORMATS[kind])
    if kind in ("train", "test", "preprocessing"):
        require(prepared, "Confirm ML preparation first.")
        if kind != "preprocessing":
            part = prepared[0][kind]
            return table_bytes(part, list(part), "csv")
        body = prepared[1]
    elif kind == "history":
        body = history
    elif kind == "features":
        body = [step for step in active if step["spec"]["op"] in FEATURES]
    elif kind == "dictionary":
        body = [step for step in active if step["spec"]["op"] in MAPPING | {"Units"}]
    elif kind == "profile":
        body = report["profile"]
    else:
        body = {k: report[k] for k in ("profile", "checks", "split", "settings")}
    return encode(dict(metadata=report["metadata"], **{kind: body}))
