"""SAFE policy on top of the shared column engine. Only the projection is assessed."""

from datetime import date
from statistics import fmean

from ..engine import run, transform, validate
from ..metrics import assess
from ..profile import summary
from .cohort import COUNTS, DIRECT, QUASI, check


def describe(table):
    cols = []
    for i, k in enumerate(table.names):
        values = [r[i] for r in table.rows]
        stats = summary(
            values, categorical=k not in (*COUNTS, "birth_date", "first_encounter_date")
        )
        if k in DIRECT:
            role, method, reason = (
                "Direct",
                "Remove",
                "Identity field · only presence retained",
            )
            stats.update(type="Presence", distinct=None)
        elif k in QUASI:
            role, method, reason = (
                "Quasi",
                {
                    "birth_date": "Age band",
                    "postal_code": "Prefix",
                    "gender": "Keep",
                }.get(k, "Remove"),
                "Demographic, location or event date",
            )
        else:
            role, method, reason = (
                "Sensitive",
                (
                    "Keep"
                    if k == "first_condition"
                    else "Interval"
                    if k == "encounters"
                    else "Remove"
                ),
                "Clinical code or event count",
            )
        if stats["missing"] == len(values):
            method = "Remove"
        cols.append(
            dict(
                name=k,
                role=role,
                method=method,
                reason=reason,
                confidence="High" if role == "Direct" else "Medium",
                locked=k in DIRECT,
                **stats,
            )
        )
    return {
        "rows": len(table.rows),
        "columns": cols,
        "missing": sum(c["missing"] for c in cols),
        "duplicates": len(table.rows) - len(set(table.rows)),
    }


def defaults(info):
    return {
        "k": 3,
        "suppress": True,
        "pseudonym": False,
        "rules": [
            {
                "role": c["role"],
                "method": c["method"],
                "width": 2 if c["method"] == "Prefix" else 10,
                "rare": 0,
            }
            for c in info["columns"]
        ],
    }


def policy(info, plan):
    rules = validate(plan, len(info["columns"]))
    for col, r in zip(info["columns"], rules, strict=True):
        if col["locked"]:
            check(
                r["role"] == "Direct" and r["method"] == "Remove",
                "Identity fields are locked for removal.",
            )
        if r["method"] == "Age band":
            check(col["name"] == "birth_date", "Use age bands only for birth dates.")
        if r["method"] == "Year":
            check(
                col["name"] in ("birth_date", "first_encounter_date"),
                "Year requires a date.",
            )
        if r["method"] == "Prefix":
            check(
                col["name"] == "postal_code" and r["width"] <= 3,
                "Use a 1–3 digit postal prefix.",
            )
        if r["method"] == "Interval":
            check(col["name"] in COUNTS, "Use intervals on event counts only.")
    return rules


def applicable(metrics, fields):
    if not metrics:
        return
    for a in metrics["attributes"]:
        f = fields[a["name"]]
        if f["distinct"] == 0:
            a["l"] = a["t"] = None
        if f["distinct"] < 2 or metrics["groups"] < 2:
            a["t"] = None


def risk(table, info, plan):
    rules = policy(info, plan)
    q = [i for i, r in enumerate(rules) if r["role"] == "Quasi"]
    s = [
        (i, table.names[i], info["columns"][i]["type"] == "Categorical")
        for i, r in enumerate(rules)
        if r["role"] == "Sensitive"
    ]
    value = assess(table.rows, q, s, plan["k"])
    applicable(value, {c["name"]: c for c in info["columns"]})
    return value


def evaluate(cohort, info, plan, created, secret):
    table = cohort.table()
    rules = policy(info, plan)
    output, r = run(table, plan, created, secret, info)
    check(not set(output.names) & set(DIRECT), "Release validation failed.")
    r["before"] = risk(table, info, plan)
    u = r["utility"]
    applicable(r["after"], {f["name"]: f["after"] for f in u["fields"]})
    warnings = r["warnings"]
    for stage in ("before", "after"):
        stats = r[stage]
        if not stats or not stats["attributes"]:
            warnings.append(
                f"No applicable grouping or sensitive fields {stage} transformation."
            )
        if stats and stats["small"]:
            warnings.append(
                f"Some groups are smaller than the target {stage} transformation."
            )
        if stats and any(a["t"] is None for a in stats["attributes"]):
            warnings.append(
                f"Some t values are unavailable {stage} transformation. Use varying categorical values in multiple groups."
            )
    if any(
        c["missing"]
        for c, rul in zip(info["columns"], rules)
        if rul["role"] == "Sensitive"
    ):
        warnings.append(
            "Sensitive values are missing. Distinct l excludes blanks. Categorical t includes them."
        )
    if len(table.rows) < plan["k"] or r["remaining"] < plan["k"]:
        warnings.append("Too few patient rows for the requested k.")
    if any(c["distinct"] and c["distinct"] > info["rows"] / 2 for c in info["columns"]):
        warnings.append(
            "Sparse or high-cardinality fields can reveal uncommon histories."
        )
    if cohort.issues:
        warnings.append(
            "Some source data could not be used. Review the ingestion issues."
        )
    if cohort.format in ("STU3", "DSTU2") and plan["pseudonym"]:
        warnings.append(
            "Metrics cover the patient table. The FHIR subset omits other resources, counts and generalised bands. It requires separate review."
        )
    if plan["pseudonym"]:
        tokens = [v[-1] for v in output.rows]
        check(len(set(tokens)) == len(tokens), "Pseudonym collision. Release blocked.")
    changed = eligible = 0
    for i, (n, rule) in enumerate(zip(table.names, rules, strict=True)):
        if rule["method"] == "Remove":
            continue
        j = output.names.index(n)
        old = [v[i] for v in table.rows if v[i] is not None]
        new = [v[j] for v in output.rows if v[j] is not None]
        comp = u["fields"][j]
        comp["preserved"] = (
            len(set(old) & set(new)) / len(set(old))
            if old and output.rows and comp["before"]["type"] == "Categorical"
            else None
        )
        if rule["method"] == "Interval" and old:
            # Counts are integers. [0, 10) represents 0 through 9.
            width = rule["width"]
            comp["midpointMAE"] = fmean(
                abs(int(x) % width - (width - 1) / 2) for x in old
            )
        if rule["method"] != "Keep":
            eligible += len(old)
            changed += sum(
                transform(
                    x, rule["method"], rule["width"], date.fromisoformat(created[:10])
                )
                != x
                for x in old
            )
    u["generalised"] = changed / eligible if eligible else None
    u["generalisedCells"] = changed
    u["eligibleCells"] = eligible
    return output, r


def aggregate(r):
    return {
        k: {a: v for a, v in obj.items() if a != "belowRows"}
        if k in ("before", "after") and obj
        else obj
        for k, obj in r.items()
        if k != "preview"
    }
