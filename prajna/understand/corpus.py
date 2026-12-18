"""File-backed, versioned PMC inventory. Never extract a member to a source path."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import struct
import tempfile
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from prajna.clinical import model, notes
from prajna.validation import Invalid, label
from prajna.vision.images import LIMIT, webp

NAMES = ("PMC3.zip", "PMC4.zip")
EXPECTED = {
    "PMC3.zip": "9eef5ce003b7f695ede9969171ce8a7349005a96ddef43bdc54c304e170aac63",
    "PMC4.zip": "52183f2de7050651d97e7a282441e638c004b5a1cbcd91c78a48c61dc130c7f2",
}
SCHEMA = """
CREATE TABLE source (archive TEXT PRIMARY KEY, location TEXT, digest TEXT);
CREATE TABLE image (id INTEGER PRIMARY KEY, archive TEXT, ordinal INTEGER, path TEXT,
 article TEXT, figure TEXT, panel TEXT, digest TEXT, width INTEGER, height INTEGER,
 status TEXT, UNIQUE(archive, ordinal));
CREATE INDEX image_path ON image(archive,path);
CREATE INDEX image_content ON image(digest);
CREATE TABLE narrative (id TEXT PRIMARY KEY, article TEXT, text TEXT, line INTEGER, review TEXT);
CREATE TABLE claim (case_id TEXT, archive TEXT, path TEXT, figure TEXT, reference TEXT,
 caption TEXT, type TEXT, subtype TEXT, region TEXT, confirmed INTEGER);
CREATE INDEX claim_path ON claim(archive,path);
CREATE INDEX claim_case ON claim(case_id);
CREATE TABLE passage (case_id TEXT, start INTEGER, end INTEGER, vector BLOB);
CREATE VIEW mapped AS SELECT i.*, c.case_id,c.reference,c.caption,c.type,c.subtype,c.region
 FROM image i LEFT JOIN claim c ON i.archive=c.archive AND i.path=c.path AND i.status='linked';
"""


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def locate(folder):
    found = {}
    for base, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = [
            d
            for d in dirs
            if d not in (".git", ".venv", ".data", "node_modules", "__MACOSX")
        ]
        for name in NAMES:
            if name in files:
                path = Path(base) / name
                if name in found or path.is_symlink() or not path.is_file():
                    raise Invalid(
                        "Use one regular file per archive name in the selected folder."
                    )
                found[name] = path.resolve()
    if not found:
        raise Invalid("No PMC3.zip or PMC4.zip found. Check the local folder.")
    return [found[n] for n in NAMES if n in found]


def safe_path(path):
    if (
        not isinstance(path, str)
        or not path
        or len(path) > 512
        or re.search(r"[\\:\x00-\x1f\x7f\ud800-\udfff]", path)
        or any(part in ("", ".", "..") for part in path.split("/"))
    ):
        raise Invalid("Unsafe archive member path.")
    return path


def parse(path):
    prefix, _, rest = Path(path).stem.partition("_")
    if not re.fullmatch(r"PMC[0-9]+", prefix):
        return None, None, None
    parts = rest.rsplit("_", 3)
    if (
        len(parts) != 4
        or not parts[0]
        or not re.fullmatch("undivided|[A-Za-z]", parts[1])
        or not all(re.fullmatch("[0-9]+", v) for v in parts[2:])
    ):
        return prefix, None, None
    return prefix, parts[0], parts[1]


def bounded_zip(path):
    # Bound the central directory before ZipFile materialises its member list.
    # These releases fit standard, single-disk ZIP without ZIP64 extensions.
    with Path(path).open("rb") as stream:
        stream.seek(0, 2)
        size = stream.tell()
        if not 22 <= size <= 1024**3:
            raise Invalid("Use a standard ZIP up to 1 GiB.")
        stream.seek(max(0, size - 65557))
        tail = stream.read()
    pos = tail.rfind(b"PK\x05\x06")
    if pos < 0 or pos + 22 > len(tail):
        raise Invalid("Invalid ZIP directory.")
    disk, start, count, total, length, offset, comment = struct.unpack_from(
        "<4H2IH", tail, pos + 4
    )
    if (
        disk
        or start
        or count != total
        or total > 50000
        or length > 16 * 1024**2
        or pos + 22 + comment != len(tail)
        or offset + length + 22 + comment != size
        or (pos >= 20 and tail[pos - 20 : pos - 16] == b"PK\x06\x07")
    ):
        raise Invalid("Unsupported ZIP layout or directory size.")
    return zipfile.ZipFile(path)


def members(archive):
    entries = archive.infolist()
    if len(entries) > 50000 or sum(i.file_size for i in entries) > 2 * 1024**3:
        raise Invalid("Archive exceeds inventory limits.")
    for idx, item in enumerate(entries):
        safe_path(item.orig_filename.removesuffix("/"))
        if (
            item.orig_filename != item.filename
            or item.flag_bits & 1
            or item.compress_type not in (0, 8)
            or stat.S_ISLNK(item.external_attr >> 16)
            or item.file_size > LIMIT
            or item.file_size > max(1024**2, 200 * item.compress_size)
        ):
            raise Invalid("Unsafe archive entry or compression limit exceeded.")
        if not item.is_dir():
            yield idx, item


def fetch(archive, item):
    with archive.open(item) as stream:
        raw = stream.read(LIMIT + 1)
        if len(raw) != item.file_size or stream.read(1):
            raise Invalid("Incomplete or oversized archive member.")
        return raw


def inventory(db, path, per_folder, other, progress):
    if not 0 < path.stat().st_size <= 1024**3:
        raise Invalid("Use an archive up to 1 GiB.")
    digest = sha(path)
    match = EXPECTED.get(path.name) == digest
    if not match and not other:
        raise Invalid("SHA-256 differs from the supplied inventory. Check the release.")
    db.execute("INSERT INTO source VALUES(?,?,?)", (path.name, str(path), digest))
    folders = Counter()
    total = selected = other_files = 0
    with bounded_zip(path) as archive:
        names = Counter(i.filename for i in archive.infolist())
        for ordinal, item in members(archive):
            name = item.filename
            if not name.lower().endswith(".webp"):
                other_files += 1
                continue
            total += 1
            folder = name.rpartition("/")[0]
            if per_folder and folders[folder] >= per_folder:
                continue
            folders[folder] += 1
            raw = fetch(archive, item)
            try:
                info = webp(raw, preview=False)
            except Invalid:
                info = {}
            db.execute(
                "INSERT INTO image VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",
                (
                    path.name,
                    ordinal,
                    name,
                    *parse(name),
                    hashlib.sha256(raw).hexdigest(),
                    info.get("width"),
                    info.get("height"),
                    "duplicate path"
                    if names[name] > 1
                    else "unresolved"
                    if info
                    else "invalid",
                ),
            )
            selected += 1
            if selected % 100 == 0:
                db.commit()
                progress(f"{path.name} · {selected} figures checked")
    if sha(path) != digest:
        raise Invalid("Archive changed during import.")
    return {
        "sha256": digest,
        "audit_match": match,
        "webp_entries": total,
        "selected": selected,
        "other_files": other_files,
    }


def unique_fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise Invalid("Duplicate companion field.")
    return dict(pairs)


def supported_reference(ref, text, caption):
    """Exact narrative anchor. Reject contradictory leading figure labels."""
    pattern = r"(?i:fig(?:ure)?\.?\s+)([A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)"
    match = re.fullmatch(pattern, ref)
    if (
        not match
        or len(ref) > 48
        or not re.search(r"(?<!\w)" + re.escape(ref) + r"(?!\w|[.-]\w)", text)
    ):
        return False
    caption_id = re.match(pattern, caption)
    return not caption_id or caption_id[1].casefold() == match[1].casefold()


def companions(db, path, limit, progress):
    """One explicitly delimited case per line. Ignore no malformed records."""
    with path.open("rb") as stream:
        count = 0
        while line := stream.readline(512 * 1024 + 1):
            if len(line) > 512 * 1024:
                raise Invalid("A case exceeds the 512 KiB line limit.")
            count += 1
            if count > limit:
                return False
            row = json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields)
            if (
                not isinstance(row, dict)
                or not {"case_id", "article", "text"} <= row.keys()
            ):
                raise Invalid("Missing required case fields.")
            key, article, text = row["case_id"], row["article"], row["text"]
            if (
                not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", label(key, 100))
                or key != key.strip()
                or not re.fullmatch(r"PMC[0-9]+", label(article))
                or article != article.strip()
            ):
                raise Invalid("Invalid case or article identifier.")
            notes.extract(text)
            if "\r" in text:
                raise Invalid("Normalise narrative line endings to LF before import.")
            db.execute(
                "INSERT INTO narrative VALUES(?,?,?,?,NULL)",
                (key, article, text, count),
            )
            figures = row.get("figures", [])
            if not isinstance(figures, list) or len(figures) > 100:
                raise Invalid("Use a list of up to 100 figures per case.")
            for fig in figures:
                if not isinstance(fig, dict) or fig.get("archive") not in NAMES:
                    raise Invalid("Specify the source archive for each figure.")
                member = safe_path(fig.get("path"))
                values = [
                    label(fig[k], 4000 if k == "caption" else 200)
                    if fig.get(k)
                    else None
                    for k in (
                        "figure",
                        "reference",
                        "caption",
                        "type",
                        "subtype",
                        "region",
                    )
                ]
                stem, ref, caption = values[:3]
                # The companion must explicitly attest to the pairing. A filename
                # match alone, even in a single-case article, is insufficient.
                ok = bool(
                    fig.get("confirmed") is True
                    and caption
                    and stem
                    and ref
                    and parse(member)[:2] == (article, stem)
                    and supported_reference(ref, text, caption)
                )
                db.execute(
                    "INSERT INTO claim VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (key, fig["archive"], member, *values, ok),
                )
            if count % 100 == 0:
                db.commit()
                progress(f"{count} narratives checked")
    return True


def reconcile(db, complete):
    db.execute(
        """UPDATE image AS i SET status=CASE
        WHEN status='duplicate path' THEN 'duplicate path'
        WHEN width IS NULL THEN 'invalid'
        WHEN (SELECT count(*) FROM claim c WHERE c.archive=i.archive AND c.path=i.path)>1 THEN 'ambiguous'
        WHEN EXISTS (SELECT 1 FROM claim c WHERE c.archive=i.archive AND c.path=i.path AND confirmed=1) THEN 'linked'
        WHEN EXISTS (SELECT 1 FROM claim c WHERE c.archive=i.archive AND c.path=i.path) THEN 'unverified'
        ELSE ? END""",
        ("orphan" if complete else "unresolved",),
    )

    def scalar(query):
        return db.execute(query).fetchone()[0]

    return {
        "images": scalar("SELECT count(*) FROM image"),
        "rejected": scalar("SELECT count(*) FROM image WHERE width IS NULL"),
        "repeated_payloads": scalar(
            "SELECT count(*)-count(DISTINCT digest) FROM image"
        ),
        "missing_figure_id": scalar("SELECT count(*) FROM image WHERE figure IS NULL"),
        "cases": scalar("SELECT count(*) FROM narrative"),
        "no_mapping": scalar(
            "SELECT count(*) FROM image i WHERE NOT EXISTS (SELECT 1 FROM claim c WHERE i.archive=c.archive AND i.path=c.path)"
        ),
        "missing_caption": scalar(
            "SELECT count(*) FROM image i WHERE NOT EXISTS (SELECT 1 FROM claim c WHERE i.archive=c.archive AND i.path=c.path AND caption IS NOT NULL)"
        ),
        "unmatched_references": scalar(
            "SELECT count(*) FROM claim c WHERE NOT EXISTS (SELECT 1 FROM image i WHERE i.archive=c.archive AND i.path=c.path)"
        ),
        "candidate_articles": scalar("SELECT count(DISTINCT article) FROM image"),
        "orphans": scalar("SELECT count(*) FROM image WHERE status='orphan'")
        if complete
        else None,
        "statuses": dict(
            db.execute("SELECT status,count(*) FROM image GROUP BY status")
        ),
    }


def build(
    root,
    paths,
    *,
    cases=None,
    per_folder=2,
    case_limit=40,
    batch=8,
    complete=False,
    other=False,
    progress=lambda message: None,
):
    from .retrieval import index

    if (
        not 0 <= per_folder <= 50000
        or not 1 <= batch <= 16
        or not 1 <= case_limit <= 100000
    ):
        raise Invalid("Check sample and batch limits.")
    if complete and (not cases or per_folder or {p.name for p in paths} != set(NAMES)):
        raise Invalid("Complete coverage requires both full archives and a companion.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="release-", dir=root))
    try:
        with closing(sqlite3.connect(folder / "index.sqlite3")) as db:
            db.row_factory = sqlite3.Row
            db.executescript(SCHEMA)
            archives = {
                p.name: inventory(db, p, per_folder, other, progress) for p in paths
            }
            if not db.execute("SELECT 1 FROM image").fetchone():
                raise Invalid("No WebP entries found.")
            companion_hash = None
            all_cases = False
            if cases:
                if (
                    not cases.is_file()
                    or cases.is_symlink()
                    or cases.stat().st_size > 1024**3
                ):
                    raise Invalid("Use a regular companion file up to 1 GiB.")
                companion_hash = sha(cases)
                all_cases = companions(db, cases, case_limit, progress)
                if sha(cases) != companion_hash or (complete and not all_cases):
                    raise Invalid(
                        "Companion changed or exceeds complete coverage limit."
                    )
                if not all_cases:
                    # Later cases may contain competing claims for the same figure.
                    db.execute("UPDATE claim SET confirmed=0")
            report = reconcile(db, complete)
            if complete and not report["cases"]:
                raise Invalid("An empty mapping cannot establish coverage.")
            report.update(
                archives=archives,
                per_folder=per_folder,
                all_cases_read=all_cases,
                companion_sha256=companion_hash,
                declared_complete=complete,
                model=model.INDEX_VERSION,
                passages=index(db, batch, progress) if report["cases"] else 0,
            )
            db.commit()
            with (folder / "manifest.jsonl").open("w", encoding="utf-8") as out:
                for row in db.execute("SELECT * FROM mapped ORDER BY id"):
                    print(json.dumps(dict(row)), file=out)
            (folder / "ingestion.json").write_text(json.dumps(report, indent=2) + "\n")
        pointer = root / (folder.name + ".tmp")
        pointer.write_text(folder.name)
        pointer.replace(root / "CURRENT")
        return folder
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
