"""Single-user SQLite store. File bytes never become filesystem paths."""

import hashlib
import json
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from .clinical import knowledge, notes
from .privacy.safe import SCHEMA as SAFE_SCHEMA
from .validation import Invalid, decode, inspect_file, label

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, canonical TEXT UNIQUE NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects ON DELETE CASCADE,
    name TEXT NOT NULL, kind TEXT NOT NULL, info TEXT NOT NULL, size INTEGER NOT NULL,
    digest TEXT NOT NULL, content BLOB NOT NULL, created TEXT NOT NULL,
    UNIQUE(project, digest)
);
CREATE TABLE IF NOT EXISTS privacy_runs (
    dataset TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE,
    created TEXT NOT NULL, plan TEXT NOT NULL, secret BLOB NOT NULL,
    identifiers INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS refinery_steps (
    dataset TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL, created TEXT NOT NULL, event TEXT NOT NULL,
    PRIMARY KEY(dataset, revision)
);
CREATE TABLE IF NOT EXISTS refinery_sources (
    dataset TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE,
    engine TEXT NOT NULL, status TEXT NOT NULL, stamp TEXT NOT NULL
);
"""


def now():
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connection() as db:
            db.executescript(SCHEMA + knowledge.SCHEMA + notes.SCHEMA + SAFE_SCHEMA)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def snapshot(self):
        with self.connection() as db:
            db.execute("BEGIN")
            projects = [
                dict(row)
                for row in db.execute(
                    """SELECT p.id, p.name, p.created, coalesce(max(d.created),p.created) updated
                   FROM projects p LEFT JOIN datasets d ON p.id=d.project
                   GROUP BY p.id ORDER BY updated DESC"""
                )
            ]
            datasets = [
                dict(dict(row), info=json.loads(row["info"]))
                for row in db.execute(
                    "SELECT id,project,name,kind,info,size,created FROM datasets ORDER BY created DESC"
                )
            ]
            documents = knowledge.inventory(db)
            refinery = [
                dict(r)
                for r in db.execute(
                    "SELECT dataset,max(revision) AS revision,max(created) AS created FROM refinery_steps GROUP BY dataset ORDER BY created DESC"
                )
            ]
            reviews = [
                dict(r)
                for r in db.execute("SELECT dataset,updated FROM clinical_reviews")
            ]
            runs = [
                dict(row)
                for row in db.execute(
                    "SELECT dataset,created,identifiers FROM privacy_runs ORDER BY created DESC"
                )
            ]
        usage = shutil.disk_usage(self.path.parent)
        return {
            "documents": documents,
            "refinery": refinery,
            "reviews": reviews,
            "projects": projects,
            "runs": runs,
            "datasets": datasets,
            "free": usage.free,
            "total": usage.total,
        }

    @staticmethod
    def create(db, value):
        name = label(value)
        key = uuid4().hex
        try:
            db.execute(
                "INSERT INTO projects VALUES(?,?,?,?)",
                (key, name, name.casefold(), now()),
            )
        except sqlite3.IntegrityError:
            raise Invalid("This project name is already in use.") from None
        return key

    def execute(self, command):
        if not isinstance(command, dict):
            raise Invalid("Invalid request.")
        action = command.get("action")
        key = command.get("id")
        if key is not None and not isinstance(key, str):
            raise Invalid("Invalid selection.")
        with self.connection() as db:
            if action == "create":
                return self.create(db, command.get("name"))
            if action == "upload":
                raw = decode(command.get("content"))
                name, kind, info = inspect_file(command.get("file"), raw)
                if key is None:
                    key = self.create(db, command.get("name"))
                elif not db.execute(
                    "SELECT 1 FROM projects WHERE id=?", (key,)
                ).fetchone():
                    raise Invalid("Project no longer available. Refresh the workspace.")
                try:
                    db.execute(
                        "INSERT INTO datasets VALUES(?,?,?,?,?,?,?,?,?)",
                        (
                            uuid4().hex,
                            key,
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
                    raise Invalid("This file already exists in the project.") from None
                return key
            if action in ("deleteProject", "deleteFile"):
                table = "projects" if action == "deleteProject" else "datasets"
                if not db.execute(f"DELETE FROM {table} WHERE id=?", (key,)).rowcount:
                    raise Invalid("Item already removed.")
                return None
            if action != "refresh":
                raise Invalid("Unknown request.")
