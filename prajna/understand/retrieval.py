"""Bounded exact inner-product search over source ranges, one hit per case."""

from prajna.clinical import model
from prajna.clinical.knowledge import canonical
from prajna.validation import Invalid, label


def index(db, batch, progress):
    pending = []
    total = 0

    def flush():
        vectors = model.encode([r[3] for r in pending])
        db.executemany(
            "INSERT INTO passage VALUES(?,?,?,?)",
            ((*row[:3], v.tobytes()) for row, v in zip(pending, vectors, strict=True)),
        )
        pending.clear()

    for key, text in db.execute("SELECT id,text FROM narrative ORDER BY line"):
        spans = model.offsets(text)
        for start in range(0, len(spans), 174):
            end = min(start + 210, len(spans))
            a, b = spans[start][0], spans[end - 1][1]
            pending.append((key, a, b, text[a:b]))
            total += 1
            if len(pending) == batch:
                flush()
                if total % (batch * 8) == 0:
                    db.commit()
                    progress(f"{total} passages embedded")
            if end == len(spans):
                break
    if pending:
        flush()
    return total


def search(db, query, linked=False):
    import faiss
    import numpy as np

    query = label(query, 600)
    if len(model.offsets(query)) > 250:
        raise Invalid("Shorten the phenotype query.")
    variants = [query]
    normal = canonical(query)
    if normal != query.lower() and len(model.offsets(normal)) <= 250:
        variants.append(normal)
    vectors = model.encode(variants)
    stmt = "SELECT case_id,start,end,vector FROM passage"
    if linked:
        stmt += " WHERE case_id IN (SELECT case_id FROM mapped WHERE status='linked')"
    rows = db.execute(stmt)
    best = {}
    # Rank all rows in small shards so one long narrative cannot crowd out
    # other cases. Keep the best ten distinct cases across shard boundaries.
    while shard := rows.fetchmany(2048):
        idx = faiss.IndexFlatIP(model.DIM)
        idx.add(
            np.frombuffer(b"".join(r[3] for r in shard), dtype="<f4").reshape(
                len(shard), model.DIM
            )
        )
        scores, positions = idx.search(vectors, len(shard))
        for score, pos in zip(scores.flat, positions.flat, strict=True):
            key, a, b, _ = shard[pos]
            if score >= 0.25 and (key not in best or score > best[key][0]):
                best[key] = (float(score), a, b)
        best = dict(sorted(best.items(), key=lambda pair: -pair[1][0])[:10])
    hits = []
    for key, (score, a, b) in best.items():
        article, line, text = db.execute(
            "SELECT article,line,text FROM narrative WHERE id=?", (key,)
        ).fetchone()
        images = [
            row[0]
            for row in db.execute(
                "SELECT id FROM mapped WHERE case_id=? ORDER BY id", (key,)
            )
        ]
        hits.append(
            {
                "id": key,
                "article": article,
                "line": line,
                "passage": text[a:b],
                "start": a,
                "end": b,
                "score": round(score, 4),
                "images": images,
            }
        )
    return hits
