"""Session-only cohort data and persistent aggregate receipts, scoped by fingerprint."""

import base64
import hmac
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4

from prajna.store import now
from prajna.validation import Invalid

from ..report import pdf
from ..service import export
from .assessment import aggregate, defaults, describe, evaluate, risk
from .cohort import ARCHIVES, FIELDS, Cohort, check
from .ingest import LIMIT, batches
from .release import bundle, digest

ROOT = Path(__file__).resolve().parents[3]


def directory():
    return Path(os.getenv("PRAJNA_SAFE_DIR", ROOT / ".data" / "synthea")).expanduser()


def available():
    return [key for key, file in ARCHIVES.items() if (directory() / file).is_file()]


def source(cmd):
    fmt = cmd.get("format")
    check(isinstance(fmt, str) and fmt in ARCHIVES, "Choose a source format.")
    if cmd.get("local") is True:
        try:
            with (directory() / ARCHIVES[fmt]).open("rb") as f:
                return f.read(LIMIT + 1)
        except OSError:
            raise Invalid(
                "Local ZIP unavailable. Check the configured directory."
            ) from None
    data = cmd.get("content")
    check(
        isinstance(data, str) and len(data) <= 4 * ((LIMIT + 2) // 3),
        "Upload one ZIP up to 24 MiB.",
    )
    try:
        return base64.b64decode(data, validate=True)
    except ValueError:
        raise Invalid("Invalid archive upload.") from None


def secret(store, c):
    path = store.path.parent / "safe-token.key"
    try:
        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as f:
            f.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
    with path.open("rb") as f:
        key = f.read(33)
    check(len(key) == 32, "Local pseudonym key is invalid.")
    return hmac.digest(key, (c.format + ":" + c.digest).encode(), "sha256")


def receipt(c, result, run_id):
    return {
        "run": run_id,
        "source": c.format,
        "dataset": c.digest,
        "version": 1,
        "ruleOrder": FIELDS,
        "sourceMetadata": dict(c.metadata),
        "members": c.members,
        "bytes": c.size,
        "records": c.records,
        "patients": len(c.rows),
        "inventory": dict(c.inventory),
        "issues": dict(c.issues),
        "links": dict(c.links),
        "scope": "Per-patient projection. No cross-format matching. Counts and first available SNOMED CT condition are source-dependent.",
        "assessment": aggregate(result),
        "outputs": {},
    }


def handle(store, cmd, session):
    action = cmd["action"]
    if action in ("safeStart", "safeNext"):
        if action == "safeStart":
            session.pop("safe_state", None)
            session.pop("safe_job", None)
            job = batches(source(cmd), cmd["format"])
        else:
            job = session.pop("safe_job", None)
        check(job, "Archive session expired. Reopen the ZIP.")
        step = next(job)
        if not isinstance(step, Cohort):
            session["safe_job"] = job
            return step
        info = describe(step.table())
        plan = defaults(info)
        with store.connection() as db:
            last = db.execute(
                "SELECT metadata FROM safe_runs WHERE fingerprint=? AND format=? ORDER BY created DESC LIMIT 1",
                (step.digest, step.format),
            ).fetchone()
        if last:
            plan = json.loads(last[0])["assessment"]["plan"]
        session["safe_state"] = {"cohort": step, "info": info}
        return {
            "source": step.summary(),
            "profile": info,
            "plan": plan,
            "risk": risk(step.table(), info, plan),
            "restored": bool(last),
        }
    if action == "safeCancel":
        session.pop("safe_job", None)
        session.pop("safe_state", None)
        return {"cancelled": True}
    state = session.get("safe_state")
    check(
        state and state["cohort"].digest == cmd.get("dataset"),
        "Reopen the archive before continuing.",
    )
    c, info = state["cohort"], state["info"]
    if action == "safeAssess":
        return {"risk": risk(c.table(), info, cmd.get("plan"))}
    if action == "safePreview":
        plan = cmd.get("plan")
        stamp = now()
        risk(c.table(), info, plan)
        output, result = evaluate(
            c, info, plan, stamp, secret(store, c) if plan["pseudonym"] else b""
        )
        ticket = uuid4().hex
        state["preview"] = (ticket, output, result)
        return {"ticket": ticket, "result": result}
    if action == "safeCommit":
        pending = state.pop("preview", None)
        check(
            pending and pending[0] == cmd.get("ticket"),
            "Preview the transformation before executing.",
        )
        ticket, output, result = pending
        meta = receipt(c, result, ticket)
        with store.connection() as db:
            db.execute(
                "INSERT INTO safe_runs VALUES(?,?,?,?,?,?)",
                (
                    ticket,
                    c.digest,
                    c.format,
                    result["created"],
                    "completed",
                    json.dumps(meta, allow_nan=False),
                ),
            )
        state["saved"] = (output, result, meta)
        return {"run": ticket}
    check(
        action == "safeExport" and "saved" in state,
        "Execute the transformation before export.",
    )
    output, result, meta = state["saved"]
    check(
        cmd.get("run") == meta["run"],
        "The saved run changed. Review the latest result.",
    )
    kind = cmd.get("format")
    if kind == "pdf":
        raw = pdf(
            info,
            {
                **result,
                "warnings": [
                    f"SAFE {c.format} patient projection. Run {meta['run']}. Source SHA-256 {c.digest}.",
                    *result["warnings"],
                ],
            },
            c.size,
        )
    elif kind == "metadata":
        return json.dumps(meta, indent=2, allow_nan=False).encode()
    else:
        check(
            cmd.get("reviewed") is True and output.rows,
            "Review the residual risks and ensure records remain.",
        )
        check(kind in ("csv", "fhir"), "Choose a supported export.")
        raw = (
            export(output, "csv")
            if kind == "csv"
            else bundle(output, c.format, result["plan"])
        )
    meta["outputs"][kind] = {
        "filename": "prajna-safe-" + kind + (".json" if kind == "fhir" else "." + kind),
        "sha256": digest(raw),
    }
    with store.connection() as db:
        db.execute(
            "UPDATE safe_runs SET metadata=? WHERE id=?",
            (json.dumps(meta, allow_nan=False), meta["run"]),
        )
    return raw
