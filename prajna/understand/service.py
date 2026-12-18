"""Clinical command adapter. Browser commands address only an indexed release."""

import hashlib
import json
import os
import re
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

from prajna.clinical import model
from prajna.validation import Invalid, decode
from prajna.vision.images import webp

from . import demo, reading, retrieval
from .corpus import bounded_zip, fetch


def base():
    db = Path(
        os.getenv(
            "PRAJNA_DB", Path(__file__).resolve().parents[2] / ".data/workspace.sqlite3"
        )
    )
    return db.parent / (db.name + ".understand")


def describe(db, key):
    row = db.execute("SELECT * FROM mapped WHERE id=?", (key,)).fetchone()
    if not row or not row["width"]:
        raise Invalid("Choose a decodable figure.")
    path = db.execute(
        "SELECT location FROM source WHERE archive=?", (row["archive"],)
    ).fetchone()[0]
    try:
        with bounded_zip(path) as z:
            item = z.infolist()[row["ordinal"]]
            if item.filename != row["path"]:
                raise Invalid("Source changed. Rebuild the local index.")
            raw = fetch(z, item)
            if hashlib.sha256(raw).hexdigest() != row["digest"]:
                raise Invalid("Source changed. Rebuild the local index.")
    except (OSError, IndexError, zipfile.BadZipFile):
        raise Invalid(
            "Original ZIP unavailable or altered. Check the local source."
        ) from None
    return {**dict(row), **webp(raw)}


def handle(cmd):
    op = cmd.get("op")
    if op == "preview":
        return {"image": webp(decode(cmd.get("content")))}
    mode = cmd.get("mode")
    if mode not in ("demo", "local"):
        raise Invalid("Select a local index or the synthetic demo.")
    root = base() / mode
    if not (root / "CURRENT").exists():
        if mode == "demo" and op == "open":
            demo.prepare(root)
        else:
            raise Invalid("No index available. Run the local import command first.")
    release = (root / "CURRENT").read_text()
    if not re.fullmatch("release-[a-zA-Z0-9_-]+", release) or (
        op != "open" and cmd.get("release") != release
    ):
        raise Invalid("Index changed. Reopen the collection.")
    folder = root / release
    report = json.loads((folder / "ingestion.json").read_text())
    source = {"release": release, "mode": mode, "report": report}
    with closing(sqlite3.connect(folder / "index.sqlite3")) as db:
        db.row_factory = sqlite3.Row
        if op in ("open", "browse"):
            query = cmd.get("query", "")
            offset = cmd.get("offset", 0)
            if (
                not isinstance(query, str)
                or len(query) > 150
                or type(offset) != int
                or not 0 <= offset <= 100000
            ):
                raise Invalid("Check the browse filter.")
            param = (query.lower(), offset)
            cases = [
                dict(r)
                for r in db.execute(
                    """SELECT id,article,line FROM narrative
                WHERE instr(lower(id||' '||article),?) ORDER BY line LIMIT 21 OFFSET ?""",
                    param,
                )
            ]
            images = [
                dict(r)
                for r in db.execute(
                    """SELECT id,article,figure,panel,path,status,width FROM image
                WHERE instr(lower(path),?) ORDER BY id LIMIT 21 OFFSET ?""",
                    param,
                )
            ]
            return dict(
                source,
                cases=cases[:20],
                images=images[:20],
                offset=offset,
                more=len(images) > 20 or len(cases) > 20,
            )
        if op == "search":
            if report["model"] != model.INDEX_VERSION or not report["passages"]:
                raise Invalid(
                    "Index case narratives with the current MiniLM package first."
                )
            return {
                "hits": retrieval.search(
                    db, cmd.get("query"), cmd.get("linked") is True
                )
            }
        if op == "image":
            return {"image": describe(db, cmd.get("id"))}
        if op in ("read", "save"):
            if op == "save" and not isinstance(cmd.get("edits"), list):
                raise Invalid("Check review entries.")
            case = reading.read(
                db, cmd.get("id"), cmd.get("edits") if op == "save" else None
            )
            case["export"].update(
                collection=mode,
                release=release,
                sourceSha256=report["companion_sha256"],
            )
            return {"record": case}
    raise Invalid("Choose an UNDERSTAND workflow.")
