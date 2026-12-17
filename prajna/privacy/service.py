"""Bind analysis to one immutable project file. Persist a replay plan, never a second copy."""

import csv
import io
import json
import secrets

from prajna.store import now
from prajna.validation import Invalid

from .engine import ReviewRequired, run
from .profile import numeric, profile, read_table
from .report import pdf


def spreadsheet(value):
    if (
        value
        and not numeric(value)
        and value.lstrip().startswith(("=", "+", "-", "@", "'", "＝", "＋", "－", "＠"))
    ):
        return "'" + value
    return value


def export(table, fmt):
    if not table.rows:
        raise Invalid("No records to export.")
    if fmt == "csv":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        for row in [table.names, *table.rows]:
            writer.writerow(map(spreadsheet, row))
        return stream.getvalue().encode("utf-8-sig")
    if fmt == "json":
        # Avoid repeating extremely long keys across very large, sparse tables.
        if sum(len(n.encode()) for n in table.names) * len(table.rows) > 48 * 1024**2:
            raise Invalid(
                "JSON would repeat over 48 MiB of keys. Use CSV or shorten column headings."
            )
        return (
            b"[\n"
            + b",\n".join(
                json.dumps(
                    dict(zip(table.names, row, strict=True)), ensure_ascii=False
                ).encode()
                for row in table.rows
            )
            + b"\n]"
        )
    raise Invalid("Choose CSV, JSON or PDF.")


def privacy_request(store, command):
    key = command.get("id")
    if not isinstance(key, str):
        raise Invalid("Choose a dataset.")
    with store.connection() as db:
        source = db.execute(
            "SELECT kind,content,size FROM datasets WHERE id=?", (key,)
        ).fetchone()
        if not source:
            raise Invalid("The dataset was removed. Refresh the workspace.")
        table = read_table(source["kind"], source["content"])
        saved = db.execute(
            "SELECT * FROM privacy_runs WHERE dataset=?", (key,)
        ).fetchone()
        action = command["action"]
        if action == "exportPrivacy" and (
            not saved or saved["created"] != command.get("created")
        ):
            raise Invalid(
                "The saved result changed. Reopen the dataset before exporting."
            )
        info = profile(table)
        response = {"dataset": key, "profile": info}
        if action == "protect":
            plan = command.get("plan")
            secret = saved["secret"] if saved else secrets.token_bytes(32)
            stamp = now()
        elif saved:
            plan = json.loads(saved["plan"])
            secret = saved["secret"]
            stamp = saved["created"]
        else:
            return response
        try:
            output, result = run(table, plan, stamp, secret, info)
        except ReviewRequired as error:
            # A legacy override can be reviewed without silently replaying or exporting it.
            if action == "profile":
                return {**response, "reviewPlan": plan, "reviewMessage": str(error)}
            raise
        if action == "protect":
            db.execute(
                """INSERT INTO privacy_runs(dataset,created,plan,secret,identifiers) VALUES(?,?,?,?,?)
                        ON CONFLICT(dataset) DO UPDATE SET created=excluded.created,plan=excluded.plan,
                        identifiers=excluded.identifiers,secret=excluded.secret""",
                (key, stamp, json.dumps(plan), secret, result["identifiers"]),
            )
        if action == "exportPrivacy":
            fmt = command.get("format")
            return (
                pdf(info, result, source["size"])
                if fmt == "pdf"
                else export(output, fmt)
            )
        return {**response, "result": result}
