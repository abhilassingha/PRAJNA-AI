"""Only the current bounded model input and class maps live in session memory."""

import base64
import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from prajna.clinical import knowledge
from prajna.validation import Invalid

from . import model
from .images import LIMIT, explain, prepare


def source(store, cmd):
    if cmd.get("authorised") is not True:
        raise Invalid(
            "Confirm permission and check that the image is free of identifiers."
        )
    key = cmd.get("id")
    if key is not None:
        with store.connection() as db:
            row = db.execute(
                "SELECT name,content FROM datasets WHERE id=? AND kind IN ('PNG','JPEG','JPG')",
                (key,),
            ).fetchone()
        if not row:
            raise Invalid("Choose a valid project image.")
        return row["name"], row["content"]
    encoded = cmd.get("content")
    if not isinstance(encoded, str) or len(encoded) > 4 * ((LIMIT + 2) // 3):
        raise Invalid("Choose an image up to 16 MiB.")
    try:
        return cmd.get("file"), base64.b64decode(encoded, validate=True)
    except ValueError:
        raise Invalid("Invalid image upload.") from None


def references(store, question):
    result = knowledge.search(store, question)
    supported = [h for h in result["hits"] if h["excerpt"]]
    result["hits"] = (supported or result["hits"])[:3]
    for hit in result["hits"]:
        # Limit reproduction to a short contiguous span of the retrieved page.
        text = hit["excerpt"] or hit["passage"]
        hit["shortened"] = len(text) > 420
        hit["passage"] = text[:420]
        hit["excerpt"] = None
    # Even a high-scoring passage is background reading, never image evidence.
    result["answer"] = None
    return result


def handle(store, cmd, session):
    action = cmd["action"]
    if action == "visionSearch":
        return references(store, cmd.get("question"))
    if action == "visionPrepare":
        session.pop("vision_frame", None)
        name, raw = source(store, cmd)
        info, pixels = prepare(name, raw, cmd.get("modality"))
        key = uuid4().hex
        session["vision_frame"] = {
            "key": key,
            "pixels": pixels,
            "eligible": info["eligible"],
            "phantom": info["syntheticPhantom"],
        }
        return {**info, "key": key, "digest": hashlib.sha256(raw).hexdigest()}
    frame = session.get("vision_frame")
    if not frame or frame["key"] != cmd.get("key") or not frame["eligible"]:
        raise Invalid("Prepare a supported frontal chest radiograph before analysis.")
    if action == "visionRun":
        scores, maps = model.infer(frame["pixels"])
        frame["maps"] = maps
        frame["research"] = {
            "scored_at": datetime.now(UTC).isoformat(),
            "model": model.NAME,
            "release": model.VERSION,
            "synthetic_phantom": frame["phantom"],
            "interpretation": "Uncalibrated research scores only",
            **{"score_" + k.replace(" ", "_"): v for k, v in scores.items()},
        }
        finding = max(scores, key=scores.get)
        return {
            "scores": scores,
            "model": model.metadata(),
            "finding": finding,
            "map": explain(
                frame["pixels"],
                maps[model.LABELS.index(finding)],
                phantom=frame["phantom"],
            ),
        }
    if action == "visionMap" and "maps" in frame and cmd.get("finding") in model.LABELS:
        return explain(
            frame["pixels"],
            frame["maps"][model.LABELS.index(cmd["finding"])],
            phantom=frame["phantom"],
        )
    raise Invalid("Run analysis and select a valid finding.")
