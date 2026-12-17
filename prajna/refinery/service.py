"""Revision-checked preview and append-only replay against immutable project bytes."""

import hashlib
import json
from uuid import uuid4

from prajna.store import now

from . import bridge, cleaning, exports, ml
from .profile import direct, load, profile, require, size
from .statistics import outliers, readiness


def stack(history):
    active = []
    for event in history:
        if event["spec"]["op"] == "Undo":
            active.pop()
        else:
            active.append(event)
    return active


def replay(source, active):
    data = source
    blocked = {n for n, v in data.items() if direct(n, v)}
    # Protect exact duplicates even after a flagged field is renamed or dropped.
    identifiers = {
        tuple(data[k]) for k in blocked if any(v is not None for v in data[k])
    }
    if identifiers:
        blocked.update(k for k, values in data.items() if tuple(values) in identifiers)
    lineage = {n: {n} for n in data}
    settings = {}
    for step in active:
        spec = step["spec"]
        if spec["op"] in ("Prepare", "Assess"):
            settings = spec["settings"]
            continue
        settings = {}
        data, detail = cleaning.apply(data, spec, False)
        deps = set().union(*(lineage[k] for k in detail["inputs"]))
        protect = bool(blocked.intersection(detail["inputs"]))
        blocked.intersection_update(data)
        lineage = {n: v for n, v in lineage.items() if n in data}
        for k in detail["outputs"]:
            lineage[k] = deps
            if protect or direct(k, data[k]):
                blocked.add(k)
    return data, blocked, lineage, settings


def record(spec, detail, ref=None):
    event = dict(
        spec=spec,
        created=now(),
        reviewed=True,
        **{k: v for k, v in detail.items() if k not in ("review", "examples")},
    )
    if ref:
        event["reference"] = ref
    return event


def check_reference(db, cmd, spec):
    if not cmd.get("document"):
        return None
    require(spec["op"] in cleaning.MAPPING)
    ref = bridge.reference(db, cmd["document"], cmd.get("page"))
    ref.pop("excerpt")
    return ref


def preview(db, cmd, source, data, blocked, lineage, active):
    spec = cmd.get("spec")
    require(
        isinstance(spec, dict)
        and isinstance(spec.get("op"), str)
        and len(exports.encode(spec)) <= 16384
    )
    op = spec["op"]
    extra = {}
    ref = check_reference(db, cmd, spec)
    if op == "Undo":
        require(len(spec) == 1 and active, "There is no saved step to undo.")
        prior = active[-1]
        restored = replay(source, active[:-1])[0]
        detail = {
            "rows": prior["rows"],
            "columns": prior["columns"],
            "remaining": size(restored),
        }
        extra = {
            "undo": prior["spec"]["op"],
            "before": [size(data), len(data)],
            "after": [size(restored), len(restored)],
        }
    elif op in ("Prepare", "Assess"):
        require(set(spec) == {"op", "settings"} and isinstance(spec["settings"], dict))
        s = spec["settings"]
        if op == "Assess":
            require(
                set(s) == {"target", "group"} and s["target"],
                "Choose a target to assess.",
            )
        checks = readiness(
            data, profile(data, blocked), s.get("target"), s.get("group"), lineage
        )
        extra = {"checks": checks}
        detail = {"rows": size(data), "columns": len(data), "remaining": size(data)}
        if op == "Prepare":
            require(
                not any(e["spec"]["op"] in cleaning.GLOBAL for e in active),
                "Undo whole-table imputation, scaling or statistical exclusions before splitting. Use training-only preprocessing here.",
            )
            parts, config, summary = ml.prepare(data, s, blocked, lineage)
            detail["columns"] = summary["width"]
            extra.update(split=summary, config=config)
            extra["examples"] = []
            for (k, part), indices in zip(
                parts.items(), ml.partition(data, s), strict=True
            ):
                fields = s["numeric"] + s["categorical"]
                extra["examples"].append(
                    {
                        "row": k,
                        "before": [
                            [n, str(data[n][indices[0]])[:80]] for n in fields[:8]
                        ],
                        "after": [[n, str(v[0])[:80]] for n, v in part.items()][:8],
                    }
                )
    else:
        cleaning.validate(spec)
        if spec.get("column") in blocked:
            require(
                op
                in (
                    "Drop column",
                    "Rename",
                    "Drop missing",
                    "Trim spaces",
                    "Lowercase",
                    "Uppercase",
                ),
                "Use Privacy to transform identifiers before using them in research rules.",
            )
        require(
            spec.get("other") not in blocked,
            "Exclude identifiers from generated features.",
        )
        target = (
            active[-1]["spec"].get("settings", {}).get("target") if active else None
        )
        if target and op in cleaning.FEATURES:
            require(
                all(
                    not lineage.get(spec.get(k), set()) & lineage[target]
                    for k in ("column", "other")
                ),
                "A selected target or its derivative cannot be used to generate a feature.",
            )
        result, detail = cleaning.apply(data, spec)
        require(
            sum(len(str(v)) for vs in result.values() for v in vs if v is not None)
            <= 16_000_000,
            "Working data exceeds 16 million characters. Reduce columns or input size.",
        )
    event = record(spec, detail, ref)
    return event, dict(**detail, **extra, spec=spec, reference=ref)


def handle(store, cmd, session):
    action = cmd["action"]
    require(len(json.dumps(cmd)) <= 128_000, "Reduce the size of your request.")
    if action == "refTransfer":
        return bridge.transfer(store, cmd, session)
    key = cmd.get("id")
    require(isinstance(key, str), "Choose a dataset.")
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE" if action == "refApply" else "BEGIN")
        if action == "refReference":
            return bridge.reference(db, cmd.get("document"), cmd.get("page"))
        file = db.execute(
            """SELECT name,content,digest,engine,status,stamp FROM datasets d
            LEFT JOIN refinery_sources s ON d.id=s.dataset WHERE d.id=? AND kind IN ('CSV','JSON')""",
            (key,),
        ).fetchone()
        require(file, "Choose an existing CSV or flat JSON file.")
        require(
            hashlib.sha256(file["content"]).hexdigest() == file["digest"],
            "The stored dataset checksum changed. Verify the original import.",
        )
        source = load(file["name"], file["content"])
        history = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT event FROM refinery_steps WHERE dataset=? ORDER BY revision",
                (key,),
            )
        ]
        revision = len(history)
        if action != "refOpen":
            require(
                type(cmd.get("revision")) is int and cmd["revision"] == revision,
                "Dataset history changed. Reopen the file.",
            )
        if action == "refApply":
            pending = session.pop("refinery_preview", None)
            require(
                pending
                and pending[:3] == (key, revision, cmd.get("ticket"))
                and cmd.get("confirmed") is True,
                "Preview this step again before confirming.",
            )
            event = pending[3]
            event["created"] = now()
            revision += 1
            db.execute(
                "INSERT INTO refinery_steps VALUES(?,?,?,?)",
                (key, revision, now(), exports.encode(event).decode()),
            )
            history.append(event)
        active = stack(history)
        data, blocked, lineage, settings = replay(source, active)
        if action == "refOutliers":
            col = cmd.get("column")
            require(
                isinstance(col, str) and col in data and col not in blocked,
                "Select a numeric measurement.",
            )
            return outliers(data[col], cmd.get("method"), cmd.get("threshold"))[0]
        if action == "refPreview":
            session.pop("refinery_preview", None)
            event, detail = preview(db, cmd, source, data, blocked, lineage, active)
            require(
                len(active) < 40 or event["spec"]["op"] == "Undo",
                "Limit of 40 active steps. Undo steps or start a new import.",
            )
            require(
                len(exports.encode(history)) + len(exports.encode(event)) <= 2_000_000
                or event["spec"]["op"] == "Undo",
                "History exceeds the 2 MB safety limit. Start a new import.",
            )
            ticket = uuid4().hex
            session["refinery_preview"] = (key, revision, ticket, event)
            return dict(ticket=ticket, **detail)
        require(action in ("refOpen", "refApply", "refExport"))
        summary = profile(data, blocked)
        checks = readiness(
            data,
            summary,
            settings.get("target", ""),
            settings.get("group", ""),
            lineage,
        )
        prepared = (
            ml.prepare(data, settings, blocked, lineage)
            if "split" in settings
            else None
        )
        metadata = {
            "sourceSha256": file["digest"],
            "revision": revision,
            "engine": file["engine"] or "Project import",
            "status": file["status"]
            or "Unverified privacy status. Review identifiers before export.",
            "sourceTime": file["stamp"],
            "pipelineSha256": hashlib.sha256(
                exports.encode([s["spec"] for s in active])
            ).hexdigest(),
            "schema": 1,
        }
        report = {
            "metadata": metadata,
            "profile": summary,
            "checks": checks,
            "settings": settings,
            "split": prepared[2] if prepared else None,
        }
        if action == "refExport":
            return exports.download(
                cmd, data, report, blocked, history, active, prepared
            )
        return dict(
            **report, history=history, steps=len(active), blocked=sorted(blocked)
        )
