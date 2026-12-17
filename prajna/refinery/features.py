"""Closed set of feature operations, without expression evaluation."""

from math import log
from statistics import fmean, pstdev

from .harmonise import mapping
from .profile import DATES, MAX_CELLS, numeric, parse_date, require

FEATURES = {
    "Ratio": "other",
    "Difference": "other",
    "Product": "other",
    "Sum": "other",
    "Year": "format",
    "Month": "format",
    "Day": "format",
    "Log": "",
    "Standardise": "",
    "Indicator": "value",
    "Ordinal": "levels",
    "One-hot": "levels",
    "Group": "pairs authority version",
}
BINARY = {"Ratio", "Difference", "Product", "Sum"}


def calculate(data, s):
    op = s["op"]
    col = data[s["column"]]
    name = s["name"]
    notes = {}
    if op in BINARY:
        require(s["other"] in data, "Select another source column.")

        def combine(a, b):
            if a is None or b is None:
                return None
            a, b = numeric(a), numeric(b)
            if op == "Ratio":
                require(b != 0, "Division by zero. Resolve zero denominators first.")
                return numeric(a / b)
            return numeric({"Difference": a - b, "Product": a * b, "Sum": a + b}[op])

        values = [combine(a, b) for a, b in zip(col, data[s["other"]], strict=True)]
    elif op == "Group":
        values, notes = mapping(col, s)
    elif op in ("Year", "Month", "Day"):
        require(s["format"] in DATES and s["format"] != "Time")

        def part(v):
            dt = parse_date(v, s["format"])
            require(dt, "Invalid date for the selected format.")
            return getattr(dt, op.lower())

        values = [part(v) if v is not None else None for v in col]
    elif op in ("Ordinal", "One-hot"):
        levels = s["levels"].splitlines()
        require(
            0 < len(levels) <= 64
            and len(set(levels)) == len(levels)
            and all(v.strip() and len(v) <= 160 for v in levels),
            "Provide up to 64 distinct levels, one per line.",
        )
        lookup = {v: i for i, v in enumerate(levels)}
        require(
            all(v is None or str(v) in lookup for v in col),
            "Define every observed category explicitly.",
        )
        if op == "One-hot":
            require(
                len(col) * (len(data) + len(levels)) <= MAX_CELLS
                and len(data) + len(levels) <= 256,
                "Too many generated columns or cells.",
            )
            return {
                f"{name}_{i + 1}": [
                    int(str(v) == level) if v is not None else None for v in col
                ]
                for i, level in enumerate(levels)
            }, notes
        values = [lookup[str(v)] if v is not None else None for v in col]
    elif op == "Indicator":
        require(s["value"].strip(), "Enter a positive category.")
        values = [int(str(v) == s["value"]) if v is not None else None for v in col]
    elif op == "Log":

        def positive(v):
            n = numeric(v)
            require(n > 0, "Natural log needs positive values.")
            return log(n)

        values = [positive(v) if v is not None else None for v in col]
    else:
        nums = [numeric(v) for v in col if v is not None]
        require(nums and pstdev(nums) > 0, "Scaling needs nonconstant observed values.")
        center, scale = fmean(nums), pstdev(nums)
        values = [(numeric(v) - center) / scale if v is not None else None for v in col]
        notes = {"mean": center, "sd": scale}
    return {name: values}, notes
