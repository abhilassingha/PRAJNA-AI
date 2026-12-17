"""Column-oriented views of validated tables. Preserve text codes and explicit nulls."""

import math
import re
from collections import Counter
from datetime import datetime
from statistics import fmean, median, pstdev

import numpy as np

from prajna.privacy.profile import read_table, suggest
from prajna.validation import Invalid, inspect_file

DATES = {
    "ISO date": "%Y-%m-%d",
    "Day first": "%d/%m/%Y",
    "Month first": "%m/%d/%Y",
    "ISO timestamp": None,
    "Time": "%H:%M:%S",
}
MARKERS = {"na", "n/a", "unknown", "not recorded", "null", "none", "missing"}
MAX_CELLS = 1_500_000


def require(condition, message="Check the operation and its parameters."):
    if not condition:
        raise Invalid(message)


def load(name, raw):
    _, kind, _ = inspect_file(name, raw)
    table = read_table(kind, raw)
    require(
        len({n.casefold() for n in table.names}) == len(table.names),
        "Choose distinct column names, ignoring case.",
    )
    return {n: list(v) for n, v in zip(table.names, zip(*table.rows), strict=True)}


def size(data):
    return len(next(iter(data.values())))


def number(v):
    if type(v) in (int, float):
        n = v
    else:
        s = str(v).strip()
        if len(s) > 64 or not re.fullmatch(
            r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?", s
        ):
            return None
        n = float(s)
    return n if math.isfinite(n) and abs(n) <= 1e100 else None


def numeric(v):
    n = number(v)
    require(
        n is not None,
        "Expected finite numbers within ±1e100. Review the source values.",
    )
    return n


def parse_date(v, fmt):
    try:
        s = str(v).strip()
        if len(s) > 64:
            return None
        if fmt == "ISO timestamp":
            if not re.match(r"^\d{4}-\d\d-\d\d[T ]\d\d:\d\d", s):
                return None
            return datetime.fromisoformat(s)
        return datetime.strptime(s, DATES[fmt])
    except (ValueError, OverflowError):
        return None


def quartiles(nums):
    return [float(q) for q in np.percentile(nums, [25, 75])]


def stats(nums):
    a, b = quartiles(nums)
    return {
        "mean": fmean(nums),
        "median": median(nums),
        "sd": pstdev(nums),
        "minimum": min(nums),
        "maximum": max(nums),
        "q1": a,
        "q3": b,
        "iqr": b - a,
    }


def direct(name, values):
    if name.casefold() == "record_token":
        return True
    return suggest(name, [str(v) for v in values if v is not None], "")[0] == "Direct"


def describe(name, values, protected=False):
    observed = [v for v in values if v is not None]
    counts = Counter(observed)
    total = len(observed)
    distinct = len(counts)
    missing = len(values) - total
    nums = [n for v in observed if (n := number(v)) is not None]
    valid = invalid = ambiguous = 0
    variants = set()
    for v in counts:
        s = str(v).strip()
        variants.add(" ".join(s.casefold().split()))
        if re.match(r"^\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", s):
            options = {
                dt for fmt in DATES if fmt != "Time" and (dt := parse_date(v, fmt))
            }
            if options:
                valid += counts[v]
            else:
                invalid += counts[v]
            if len(options) > 1:
                ambiguous += counts[v]
    kind = (
        "Empty"
        if not total
        else "Numeric"
        if len(nums) == total
        else "Date"
        if valid == total
        else "Categorical"
    )
    if total and all(type(v) is bool for v in observed):
        kind = "Boolean"
    role, _, reason = suggest(name, [str(v) for v in observed], kind)
    if protected or name.casefold() == "record_token":
        role, reason = "Direct", "Identifier or derived from a flagged field"
    if role == "Direct" and total:
        kind = "Categorical"
    flags = []
    if not total:
        flags.append("All missing")
    elif distinct == 1:
        flags.append("Constant")
    elif max(counts.values()) / total >= 0.95:
        flags.append("Near constant")
    if distinct >= 20 and distinct / total >= 0.8:
        flags.append("High cardinality")
    if len(variants) < distinct:
        flags.append("Case or spacing variants")
    if invalid:
        flags.append("Invalid date candidates")
    if ambiguous:
        flags.append("Ambiguous dates")
    if 0 < len(nums) < total:
        flags.append("Mixed numeric and text")
    if role in ("Direct", "Sensitive", "Quasi"):
        flags.append(reason)
    return {
        "name": name,
        "type": kind,
        "role": role,
        "flags": flags,
        "missing": missing,
        "missingPercent": 100 * missing / len(values),
        "unique": distinct,
        "markers": sum(
            counts[v] for v in counts if str(v).strip().casefold() in MARKERS
        ),
        "dates": {"valid": valid, "invalid": invalid, "ambiguous": ambiguous},
        "numericCount": len(nums),
        "distribution": stats(nums) if kind == "Numeric" else None,
        "frequencies": []
        if role == "Direct"
        else [[str(v)[:100], n] for v, n in counts.most_common(20)],
    }


def profile(data, blocked=()):
    cols = []
    seen = {}
    for name, values in data.items():
        col = describe(name, values, name in blocked)
        key = tuple(values)
        if key in seen:
            col["duplicateOf"] = seen[key]
            col["flags"].append("Duplicate column")
        else:
            seen[key] = name
        cols.append(col)
    return {
        "rows": size(data),
        "width": len(cols),
        "columns": cols,
        "missing": sum(c["missing"] for c in cols),
        "duplicates": size(data) - len(set(zip(*data.values()))),
    }
