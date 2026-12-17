"""Apply a reviewed plan. No raw records are written by the engine."""

import hmac
from collections import Counter
from datetime import date
from decimal import Decimal
from math import floor

from prajna.validation import Invalid

from .metrics import assess, classes, utility
from .profile import Table, iso, numeric, preview, profile

METHODS = {
    "Direct": {"Remove"},
    "Quasi": {"Keep", "Remove", "Year", "Age band", "Interval", "Prefix"},
    "Sensitive": {"Keep", "Remove", "Interval"},
}


class ReviewRequired(Invalid):
    """A previously flagged direct field needs explicit review before release."""


def integer(n, low, high):
    return type(n) is int and low <= n <= high


def validate(plan, width):
    if not isinstance(plan, dict) or set(plan) != {
        "k",
        "suppress",
        "pseudonym",
        "rules",
    }:
        raise Invalid("Review the privacy configuration.")
    if not integer(plan["k"], 2, 50000) or not all(
        type(plan[k]) is bool for k in ("suppress", "pseudonym")
    ):
        raise Invalid("Choose a whole target k from 2 to 50,000.")
    rules = plan["rules"]
    if not isinstance(rules, list) or len(rules) != width:
        raise Invalid("Review all columns before processing.")
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) - {"falsePositive"} != {
            "role",
            "method",
            "width",
            "rare",
        }:
            raise Invalid("Review the column rules.")
        if type(rule.get("falsePositive", False)) is not bool:
            raise Invalid("Check the direct identifier review.")
        role, method = rule["role"], rule["method"]
        if (
            not isinstance(role, str)
            or not isinstance(method, str)
            or method not in METHODS.get(role, set())
        ):
            raise Invalid("Classify every field and remove all direct identifiers.")
        if not integer(rule["width"], 1, 20 if method == "Prefix" else 1000000):
            raise Invalid("Enter a positive whole interval or a prefix length of 1–20.")
        if not integer(rule["rare"], 0, 50000):
            raise Invalid("Use a rare-value threshold of 0–50,000.")
    if all(r["method"] == "Remove" for r in rules):
        raise Invalid("Keep at least one non-direct column.")
    return rules


def transform(value, method, width, reference):
    if value is None or method == "Keep":
        return value
    if method == "Prefix":
        return value.strip()[:width]
    if method == "Interval":
        if not numeric(value):
            raise Invalid(
                "Intervals require decimal numbers. Check the indicated column or remove it."
            )
        start = floor(Decimal(value) / width) * width
        return f"[{start}, {start + width})"
    when = iso(value)
    if not when:
        raise Invalid("Dates must use YYYY-MM-DD. Correct or remove the field.")
    if method == "Year":
        return str(when.year)
    if when > reference:
        raise Invalid("Birth dates cannot be in the future.")
    age = (
        reference.year
        - when.year
        - ((reference.month, reference.day) < (when.month, when.day))
    )
    start = age // width * width
    return f"{start}–{start + width - 1}"


def run(table, plan, stamp, secret, info=None):
    if not table.rows:
        raise Invalid("There are no source records to assess.")
    rules = validate(plan, len(table.names))
    reference = date.fromisoformat(stamp[:10])
    info = info or profile(table)
    kept = [i for i, r in enumerate(rules) if r["method"] != "Remove"]
    quasi = [i for i, r in enumerate(rules) if r["role"] == "Quasi"]
    released_q = [j for j, i in enumerate(kept) if i in quasi]
    if plan["suppress"] and not released_q:
        raise Invalid(
            "Keep a quasi-identifier to suppress small groups, or switch off group suppression."
        )
    names = [table.names[i] for i in kept]
    if plan["pseudonym"] and any(name.casefold() == "record_token" for name in names):
        raise Invalid(
            "Remove the existing record_token field before adding random IDs."
        )
    masks = [0] * len(rules)
    columns = []
    warnings = []
    for i in kept:
        rule = rules[i]
        if info["columns"][i]["role"] == "Direct" and not rule.get("falsePositive"):
            raise ReviewRequired(
                f"Column {i + 1} was flagged as a direct identifier. Remove it or confirm a false positive before retaining it."
            )
        try:
            values = [
                transform(row[i], rule["method"], rule["width"], reference)
                for row in table.rows
            ]
        except Invalid as exc:
            raise Invalid(f"Column {i + 1} · {exc}") from None
        if rule["rare"] > 1:
            counts = Counter(values)
            for index, value in enumerate(values):
                if value is not None and counts[value] < rule["rare"]:
                    values[index] = None
                    masks[i] += 1
        if info["columns"][i]["role"] in ("Direct", "Review"):
            warnings.append(
                f"Column {i + 1} was flagged for review or possible identifiers and is retained."
            )
        columns.append(values)
    rows = list(zip(*columns, strict=True))
    target = plan["k"]
    sizes = (
        {key: len(group) for key, group in classes(rows, released_q).items()}
        if plan["suppress"]
        else {}
    )
    retained = [
        i
        for i, row in enumerate(rows)
        if not plan["suppress"] or sizes[tuple(row[j] for j in released_q)] >= target
    ]
    output = Table(names, [rows[i] for i in retained])
    changes = sum(
        rows[idx][j] != table.rows[idx][i]
        for idx in retained
        for j, i in enumerate(kept)
    )
    sensitive = [
        (i, table.names[i], info["columns"][i]["type"] == "Categorical")
        for i, r in enumerate(rules)
        if r["role"] == "Sensitive"
    ]
    after_s = [
        (kept.index(i), name, cat or rules[i]["method"] == "Interval")
        for i, name, cat in sensitive
        if i in kept
    ]
    before = assess(table.rows, quasi, sensitive, target)
    after = assess(output.rows, released_q, after_s, target, retained)
    if (
        output.rows
        and released_q
        and all(all(row[j] is None for row in output.rows) for j in released_q)
    ):
        warnings.append(
            "All released grouping values are missing. A single group of blank values gives little evidence about linkage risk."
        )
    if info["duplicates"]:
        warnings.append(
            "Duplicate rows contribute to group sizes. Record counts may overstate the number of distinct people."
        )
    if not retained:
        warnings.append(
            "All records were suppressed. Revise the plan before exporting data."
        )
    elif not after:
        warnings.append(
            "No quasi-identifiers remain. Group-based metrics are unavailable."
        )
    else:
        if after["below"]:
            warnings.append(
                "Some records remain below the target k. Consider broader groups or suppression."
            )
        if any(item["l"] < 2 for item in after["attributes"]):
            warnings.append(
                "Some groups contain fewer than two observed sensitive values. Attribute disclosure is possible."
            )
    if plan["pseudonym"]:
        warnings.append(
            "Pseudonymised output. Stable record tokens enable linkage across runs and are excluded from risk metrics."
        )
        output.names.append("record_token")
        output.rows = [
            row + (hmac.digest(secret, str(i).encode(), "sha256").hex()[:32],)
            for i, row in zip(retained, output.rows, strict=True)
        ]
    warnings.append(
        "Review headings, free text and external linkage risks. These checks cannot guarantee anonymity or regulatory compliance."
    )
    result = {
        "created": stamp,
        "plan": plan,
        "before": before,
        "after": after,
        "masked": masks,
        "removed": len(rows) - len(retained),
        "remaining": len(retained),
        "identifiers": sum(
            row[i] is not None
            for i, r in enumerate(rules)
            if r["role"] == "Direct"
            for row in table.rows
        ),
        "utility": utility(table, output, kept, retained, changes, info["columns"]),
        "warnings": warnings,
        "names": output.names,
        "preview": preview(output),
    }
    return output, result
