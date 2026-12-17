"""Pure replay of one reviewed step. Row positions always refer to its input."""

import re
from collections import Counter
from statistics import fmean, median

from prajna.validation import label

from .features import BINARY, FEATURES, calculate
from .harmonise import UNITS, convert, mapping
from .profile import DATES, MAX_CELLS, number, numeric, parse_date, require, size
from .statistics import outliers

RULES = {
    "Deduplicate": "",
    "Drop missing": "",
    "Drop column": "",
    "Rename": "name",
    "Trim spaces": "",
    "Lowercase": "",
    "Uppercase": "",
    "Mean": "",
    "Median": "",
    "Mode": "",
    "Numeric constant": "value",
    "Text constant": "value",
    "Convert": "type",
    "Date / time": "format",
    "Exclude invalid numbers": "",
    "Exclude invalid dates": "format",
    "Filter": "operator value",
    "Multiply": "value",
    "Add": "value",
    "Map": "pairs authority version",
    "Units": "rule name",
    "Exclude outliers": "method threshold",
}
GLOBAL = {"Mean", "Median", "Mode", "Standardise", "Exclude outliers"}
MAPPING = {"Map", "Group"}


def validate(spec):
    require(isinstance(spec, dict) and all(isinstance(v, str) for v in spec.values()))
    op = spec.get("op")
    require(op in RULES or op in FEATURES)
    fields = {"op"} if op == "Deduplicate" else {"op", "column"}
    if op in FEATURES:
        fields.add("name")
    fields.update((FEATURES.get(op) if op in FEATURES else RULES[op]).split())
    require(set(spec) == fields)
    for k, v in spec.items():
        require(
            len(v) <= (8192 if k in ("pairs", "levels") else 160)
            and not re.search(r"[\x00-\x09\x0b-\x1f\ud800-\udfff]", v)
        )
        if k not in ("pairs", "levels"):
            require("\n" not in v)
    if "name" in spec:
        require(
            spec["name"] == label(spec["name"], 120),
            "Enter a unique trimmed column name.",
        )
    if "format" in spec:
        require(spec["format"] in DATES)
    if "rule" in spec:
        require(spec["rule"] in UNITS)


def modify(col, s):
    op = s["op"]
    if op == "Map":
        return mapping(col, s)
    if op in ("Mean", "Median", "Mode", "Text constant", "Numeric constant"):
        obs = [v for v in col if v is not None]
        if op == "Mode":
            require(obs, "No observed values for mode.")
            modes = Counter(obs).most_common(2)
            require(
                len(modes) == 1 or modes[0][1] != modes[1][1],
                "Tied modes. Choose a constant explicitly.",
            )
            fill = modes[0][0]
        elif op in ("Mean", "Median"):
            require(obs, "No observed numbers for imputation.")
            fill = (fmean if op == "Mean" else median)(list(map(numeric, obs)))
        else:
            require(s["value"].strip(), "Specify a nonempty replacement.")
            fill = s["value"] if op == "Text constant" else numeric(s["value"])
            if op == "Numeric constant":
                for v in obs:
                    numeric(v)
        return [fill if v is None else v for v in col], {}
    if op == "Convert":
        require(s["type"] in ("Integer", "Number", "Text", "Boolean"))
    if op in ("Multiply", "Add"):
        factor = numeric(s["value"])

    def transform(v):
        if v is None:
            return None
        if op == "Trim spaces":
            return " ".join(str(v).split())
        if op == "Lowercase":
            return str(v).lower()
        if op == "Uppercase":
            return str(v).upper()
        if op == "Multiply":
            return numeric(numeric(v) * factor)
        if op == "Add":
            return numeric(numeric(v) + factor)
        if op == "Units":
            return convert(v, s["rule"])
        if op == "Date / time":
            dt = parse_date(v, s["format"])
            require(dt, "Invalid date or time. Check the chosen format.")
            if s["format"] == "Time":
                return dt.time().isoformat()
            if s["format"] == "ISO timestamp":
                return dt.isoformat()
            return dt.date().isoformat()
        if s["type"] == "Text":
            return str(v)
        if s["type"] == "Boolean":
            require(str(v).casefold() in ("true", "false"), "Expected true or false.")
            return str(v).casefold() == "true"
        if s["type"] == "Number":
            return numeric(v)
        n = numeric(v)
        require(
            n == int(n) and abs(n) < 2**53,
            "Expected exact integers within the safe range.",
        )
        return int(n)

    return [transform(v) for v in col], {}


def removal(data, col, s):
    op = s["op"]
    if op == "Deduplicate":
        seen = set()
        dropped = set()
        for i, row in enumerate(zip(*data.values())):
            if row in seen:
                dropped.add(i)
            else:
                seen.add(row)
        return dropped
    if op == "Exclude outliers":
        return outliers(col, s["method"], s["threshold"])[1]
    if op == "Filter":
        cmp = s["operator"]
        require(
            cmp in ("=", "≠", ">", "<", "≥", "≤", "Contains") and s["value"].strip()
        )

        def drop(v):
            if v is None:
                return True
            val = s["value"]
            if cmp == "Contains":
                return val not in str(v)
            if cmp == "=":
                return str(v) != val
            if cmp == "≠":
                return str(v) == val
            a, b = numeric(v), numeric(val)
            return not {">": a > b, "<": a < b, "≥": a >= b, "≤": a <= b}[cmp]
    elif op == "Drop missing":
        drop = lambda v: v is None
    elif op == "Exclude invalid numbers":
        drop = lambda v: v is not None and number(v) is None
    elif op == "Exclude invalid dates":
        drop = lambda v: v is not None and not parse_date(v, s["format"])
    else:
        return None
    return {i for i, v in enumerate(col) if drop(v)}


def apply(data, s, preview=True):
    validate(s)
    op = s["op"]
    key = s.get("column")
    require(op == "Deduplicate" or key in data, "Choose an existing source column.")
    col = data.get(key)
    result = data.copy()
    rows = size(data)
    notes = {}
    outputs = []
    inputs = [] if not key else [key] + ([s["other"]] if op in BINARY else [])
    removed = removal(data, col, s)
    if removed is not None:
        require(len(removed) < rows, "This step would remove every row.")
        result = {
            n: [v for i, v in enumerate(vs) if i not in removed]
            for n, vs in data.items()
        }
        changed = sorted(removed)
        width = len(data)
    elif op in ("Drop column", "Rename"):
        if op == "Drop column":
            require(len(data) > 1, "Keep at least one column.")
            del result[key]
        else:
            require(s["name"] not in data, "Name already in use.")
            result = {s["name"] if n == key else n: vs for n, vs in data.items()}
            outputs = [s["name"]]
        changed = range(rows)
        width = 1
    elif op in FEATURES:
        generated, notes = calculate(data, s)
        require(not generated.keys() & data.keys(), "Feature name already in use.")
        outputs = list(generated)
        result.update(generated)
        require(
            len(result) <= 256 and rows * len(result) <= MAX_CELLS,
            "Result exceeds 256 fields or 1.5 million cells.",
        )
        changed = range(rows)
        width = len(outputs)
    else:
        result[key], notes = modify(col, s)
        outputs = [key]
        changed = [
            i
            for i, (v, w) in enumerate(zip(col, result[key]))
            if type(v) != type(w) or v != w
        ]
        width = 1
        if op == "Units":
            require(
                s["name"] not in data,
                "Give the converted measurement a new, unit-specific heading.",
            )
            result = {s["name"] if n == key else n: vs for n, vs in result.items()}
            outputs = [s["name"]]
            changed = range(rows)
            multiplier, offset = UNITS[s["rule"]]
            notes.update(
                multiplier=multiplier,
                offset=offset,
                version="1",
                authority="Built-in dimensional conversion",
            )
    require(
        len({n.casefold() for n in result}) == len(result),
        "Column name already in use.",
    )
    require(
        changed or notes.get("reviewRows"),
        "No changes. Check the rule or choose another operation.",
    )
    detail = dict(
        rows=len(changed),
        columns=width,
        remaining=size(result),
        inputs=inputs,
        outputs=outputs,
        **notes,
    )
    if preview:

        def sample(source, idx, names):
            return [
                [
                    k,
                    source[k][idx][:120]
                    if isinstance(source[k][idx], str)
                    else source[k][idx],
                ]
                for k in names[:8]
            ]

        detail["examples"] = [
            {
                "row": i + 1,
                "before": sample(data, i, inputs or list(data)),
                "after": None if removed is not None else sample(result, i, outputs),
            }
            for i in changed[:5]
        ]
    return result, detail
