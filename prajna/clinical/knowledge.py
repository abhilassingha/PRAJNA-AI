"""One authorised, local library shared by this single-user workspace."""

import base64
import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from prajna.validation import Invalid, label

from .documents import MAX_CHUNKS, MAX_PDF, extract_pdf, passages
from .model import DIM, INDEX_VERSION, encode, offsets

SCHEMA = """
CREATE TABLE IF NOT EXISTS reference_documents(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, filename TEXT NOT NULL,
 digest TEXT NOT NULL UNIQUE, pages INTEGER NOT NULL, skipped INTEGER NOT NULL,
 scanned INTEGER NOT NULL, chunks INTEGER NOT NULL, version TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reference_passages(
 document TEXT NOT NULL REFERENCES reference_documents(id) ON DELETE CASCADE,
 ordinal INTEGER NOT NULL, page INTEGER NOT NULL, chapter TEXT NOT NULL,
 section TEXT NOT NULL, ocr INTEGER NOT NULL, partial_start INTEGER NOT NULL,
 passage TEXT NOT NULL, vector BLOB NOT NULL,
 PRIMARY KEY(document,ordinal)
);
"""
BATCH = 96
INSUFFICIENT = "The uploaded references do not contain sufficient evidence to answer this question."


def inventory(db):
    return [
        dict(dict(r), ready=r["version"] == INDEX_VERSION)
        for r in db.execute(
            "SELECT id,title,filename,pages,skipped,scanned,chunks,version,created FROM reference_documents ORDER BY created DESC"
        )
    ]


def prepare(store, command):
    if command.get("authorised") is not True:
        raise Invalid("Confirm that you have permission to index this document.")
    name = label(command.get("file"), 140)
    data = command.get("content")
    if (
        not name.lower().endswith(".pdf")
        or any(c in name for c in "/\\")
        or not isinstance(data, str)
        or len(data) > MAX_PDF * 4 // 3
    ):
        raise Invalid("Select an authorised PDF up to 30 MiB.")
    try:
        raw = base64.b64decode(data, validate=True)
    except ValueError:
        raise Invalid("Incomplete PDF upload.") from None
    digest = hashlib.sha256(raw).hexdigest()
    with store.connection() as db:
        if db.execute(
            "SELECT 1 FROM reference_documents WHERE digest=?", (digest,)
        ).fetchone():
            raise Invalid("This PDF is already in the library.")
    metadata, pages = extract_pdf(raw, command.get("ocr") is True)
    title = label(
        command.get("title") or " ".join(metadata.split()) or Path(name).stem, 300
    )
    chunks = []
    for chunk in passages(pages):
        if len(chunks) >= MAX_CHUNKS:
            raise Invalid("More than 8,000 passages. Split the PDF to index it.")
        chunks.append(chunk)
    if not chunks:
        raise Invalid("The PDF has no searchable passages.")
    return {
        "id": uuid4().hex,
        "title": title,
        "file": name,
        "digest": digest,
        "pages": len(pages),
        "skipped": sum(not p.text for p in pages),
        "scanned": sum(p.ocr and bool(p.text) for p in pages),
        "chunks": chunks,
        "vectors": [],
    }


def index_batch(store, job, *, defer_commit=False):
    chunks, vectors = job["chunks"], job["vectors"]
    batch = chunks[len(vectors) : len(vectors) + BATCH]
    if batch:
        vectors.extend(row.tobytes() for row in encode([p.text for p in batch]))
        # The browser gets a final cancellation boundary before the atomic write.
        if defer_commit or len(vectors) < len(chunks):
            return {"indexed": len(vectors), "total": len(chunks)}
    with store.connection() as db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO reference_documents VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                job["id"],
                job["title"],
                job["file"],
                job["digest"],
                job["pages"],
                job["skipped"],
                job["scanned"],
                len(chunks),
                INDEX_VERSION,
                datetime.now(UTC).isoformat(),
            ),
        )
        if not cursor.rowcount:
            raise Invalid("This PDF is already in the library.")
        db.executemany(
            "INSERT INTO reference_passages VALUES(?,?,?,?,?,?,?,?,?)",
            (
                (
                    job["id"],
                    i,
                    p.number,
                    p.chapter,
                    p.section,
                    int(p.ocr),
                    int(p.partial_start),
                    p.text,
                    vectors[i],
                )
                for i, p in enumerate(chunks)
            ),
        )
    return {"document": job["id"]}


def remove(store, key):
    with store.connection() as db:
        if (
            not isinstance(key, str)
            or not db.execute(
                "DELETE FROM reference_documents WHERE id=?", (key,)
            ).rowcount
        ):
            raise Invalid("Document already removed.")
    return {"deleted": True}


# Similarity alone can return a plausible passage even when the requested fact is absent.
# This small lexical guard only selects excerpts. It does not generate clinical statements.
_STOP = {
    "a",
    "an",
    "the",
    "what",
    "which",
    "are",
    "for",
    "of",
    "and",
    "or",
    "how",
    "do",
    "does",
    "did",
    "in",
    "to",
    "can",
    "could",
    "is",
    "be",
    "has",
    "have",
    "was",
    "with",
    "on",
    "by",
    "from",
    "this",
    "that",
    "about",
    "me",
    "tell",
    "describe",
    "give",
    "explain",
    "please",
    "patient",
    "patients",
    "reference",
    "references",
    "according",
}
_SYNONYMS = {
    "high blood pressure": "hypertension",
    "low blood pressure": "hypotension",
    "heart attack": "myocardial infarction",
    "shortness of breath": "dyspnea",
    "dyspnoea": "dyspnea",
    "breathlessness": "dyspnea",
    "raised blood pressure": "hypertension",
    "managed": "treatment",
    "manage": "treatment",
    "management": "treatment",
    "treat": "treatment",
    "treated": "treatment",
    "therapy": "treatment",
    "treatments": "treatment",
    "signs": "symptom",
    "symptoms": "symptom",
    "features": "symptom",
    "manifestations": "symptom",
    "causes": "cause",
    "caused": "cause",
    "investigations": "investigation",
    "diagnosed": "diagnosis",
    "diagnose": "diagnosis",
    "tests": "test",
}


def canonical(text):
    text = " ".join(text.lower().split())
    for src, dst in _SYNONYMS.items():
        text = re.sub(r"\b" + src + r"\b", dst, text)
    return text


def terms(text):
    return set(re.findall(r"\w+", canonical(text))) - _STOP


def matching_sentence(passage, keywords, partial_start=False):
    """Require a complete local match, never terms scattered across unrelated sentences."""
    if not keywords:
        return None
    sentences = re.split(r"(?<=[.!?])\s+|\n[ \t]*\n+", passage)
    # A window can start after a negation or other qualifier. Keep that
    # fragment available as context only.
    for sentence in sentences[1:] if partial_start else sentences:
        if re.search(
            r"\b(?:(?:no (?:available )?|insufficient )(?:data|evidence|information)"
            r"|not (?:covered|discussed|specified|provided|reported|documented|evaluated|studied|known|available)"
            r"|unknown|unavailable)\b",
            " ".join(sentence.split()),
            re.IGNORECASE,
        ):
            continue
        words = terms(sentence)
        if sentence.endswith((".", "!")) and keywords <= words and words - keywords:
            return sentence
    return None


def search(store, question):
    question = label(question, 600)
    if len(offsets(question)) > 250:
        raise Invalid("Use a shorter question.")
    import faiss
    import numpy as np

    # Keep the original semantic query and add a synonym-normalised variant.
    variants = [question]
    normal = canonical(question)
    if normal != question.lower() and len(offsets(normal)) <= 250:
        variants.append(normal)
    query = encode(variants)
    with store.connection() as db:
        db.execute("BEGIN")
        index = faiss.IndexFlatIP(DIM)
        ids = []
        cursor = db.execute(
            """SELECT p.rowid,vector FROM reference_passages p
          JOIN reference_documents d ON d.id=p.document WHERE d.version=? ORDER BY p.rowid""",
            (INDEX_VERSION,),
        )
        while batch := cursor.fetchmany(512):
            ids.extend(r[0] for r in batch)
            index.add(
                np.frombuffer(b"".join(r[1] for r in batch), dtype="<f4").reshape(
                    len(batch), DIM
                )
            )
        if not ids:
            return {"answer": None, "message": INSUFFICIENT, "hits": []}
        scores, positions = index.search(query, min(12, len(ids)))
        best = {}
        for score, pos in zip(scores.flat, positions.flat, strict=True):
            if score >= 0.2:
                best[pos] = max(best.get(pos, 0), float(score))
        hits = []
        keywords = terms(question)
        for pos, score in best.items():
            row = db.execute(
                """SELECT p.document,p.ordinal,p.page,p.chapter,p.section,p.ocr,p.partial_start,p.passage,d.title,d.filename
               FROM reference_passages p JOIN reference_documents d ON p.document=d.id WHERE p.rowid=?""",
                (ids[pos],),
            ).fetchone()
            excerpt = (
                matching_sentence(row["passage"], keywords, row["partial_start"])
                if score >= 0.40
                else None
            )
            hits.append(dict(dict(row), score=float(score), excerpt=excerpt))
    hits.sort(key=lambda h: (not h["excerpt"], -h["score"]))
    # Return a pointer to the exact stored passage. Never generate a quotation.
    answer = 0 if hits and hits[0]["excerpt"] else None
    return {
        "answer": answer,
        "message": INSUFFICIENT if answer is None else "",
        "hits": hits[:5],
    }
