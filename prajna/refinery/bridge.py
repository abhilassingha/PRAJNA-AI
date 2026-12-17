"""Explicit, single-source, validated snapshots. Never join subjects or accept client scores."""

import hashlib
import json
import sqlite3
from uuid import uuid4

from prajna.clinical import notes
from prajna.privacy.service import privacy_request
from prajna.store import now
from prajna.validation import Invalid, inspect_file

from .profile import load, require


def reference(db, doc, page):
    require(
        isinstance(doc, str) and type(page) is int and 1 <= page <= 1000,
        "Select a reference and physical page.",
    )
    row = db.execute(
        """SELECT title,digest,page,passage FROM reference_documents d
        JOIN reference_passages p ON d.id=p.document WHERE d.id=? AND page=? ORDER BY ordinal LIMIT 1""",
        (doc, page),
    ).fetchone()
    require(row, "No indexed passage on that page. Verify the document and page.")
    return {
        "title": row["title"],
        "sha256": row["digest"],
        "page": page,
        "excerpt": row["passage"][:400],
    }


def transfer(store, cmd, session):
    require(
        cmd.get("confirmed") is True,
        "Review the source and acknowledge disclosure risk.",
    )
    engine = cmd.get("engine")
    require(engine in ("Privacy", "Clinical", "Vision"))
    key = cmd.get("source")
    require(isinstance(key, str))
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        if engine == "Vision":
            frame = session.get("vision_frame")
            require(
                frame and frame["key"] == key and "research" in frame,
                "Run Vision again before transferring scores.",
            )
            project = cmd.get("project")
            require(
                isinstance(project, str)
                and db.execute(
                    "SELECT 1 FROM projects WHERE id=?", (project,)
                ).fetchone(),
                "Select the destination project.",
            )
            raw = json.dumps([frame["research"]], allow_nan=False).encode()
            status = (
                "Uncalibrated Vision research outputs. No validated clinical labels."
            )
            stamp = frame["research"]["scored_at"]
        else:
            item = db.execute(
                "SELECT project FROM datasets WHERE id=?", (key,)
            ).fetchone()
            require(item, "Select a project source.")
            project = item["project"]
            if engine == "Privacy":
                saved = db.execute(
                    "SELECT created,plan FROM privacy_runs WHERE dataset=?", (key,)
                ).fetchone()
                require(
                    saved and saved["created"] == cmd.get("stamp"),
                    "Review the current Privacy assessment first.",
                )
                stamp = saved["created"]
                raw = privacy_request(
                    store,
                    {
                        "action": "exportPrivacy",
                        "id": key,
                        "created": stamp,
                        "format": "json",
                    },
                )
                status = (
                    "Pseudonymised. Stable tokens permit linkage."
                    if json.loads(saved["plan"])["pseudonym"]
                    else "Privacy-transformed. Anonymity is not established."
                ) + " Residual disclosure risk remains."
            else:
                saved = db.execute(
                    "SELECT updated FROM clinical_reviews WHERE dataset=?", (key,)
                ).fetchone()
                require(
                    saved and saved["updated"] == cmd.get("stamp"),
                    "Save a project note review in Clinical first.",
                )
                stamp = saved["updated"]
                result = notes.note_request(store, {"id": key, "action": "analyseNote"})
                require(result["saved"] and result["entities"], "No reviewed mentions.")
                raw = json.dumps(
                    [
                        {k: e[k] for k in ("value", "category", "assertion")}
                        for e in result["entities"]
                    ],
                    ensure_ascii=False,
                ).encode()
                status = "Reviewed Clinical mentions from one note. May contain identifying phrases. Rows are mentions, not patients."
        suffix = now().replace(":", "").split(".")[0]
        name, kind, info = inspect_file(f"{engine}-research-{suffix}.json", raw)
        load(name, raw)
        dataset = uuid4().hex
        try:
            db.execute(
                "INSERT INTO datasets VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    dataset,
                    project,
                    name,
                    kind,
                    json.dumps(info),
                    len(raw),
                    hashlib.sha256(raw).hexdigest(),
                    raw,
                    now(),
                ),
            )
        except sqlite3.IntegrityError:
            raise Invalid("This snapshot already exists in the project.") from None
        db.execute(
            "INSERT INTO refinery_sources VALUES(?,?,?,?)",
            (dataset, engine, status, stamp),
        )
        return {"dataset": dataset}
