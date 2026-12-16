"""Profile validated, immutable CSV and flat JSON imports without type coercion of codes."""

import csv
import io
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import fmean, pstdev

from prajna.validation import Invalid, label


@dataclass
class Table:
    names: list[str]
    rows: list[tuple]


def cell(value):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str) and re.search(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", value
    ):
        raise Invalid("Remove binary controls or invalid Unicode from the dataset.")
    return str(value)


def read_table(kind, raw):
    text = raw.decode("utf-8-sig")
    if kind == "CSV":
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        names = next(reader, [])
        records = [row for row in reader if row]
    elif kind == "JSON":
        records = json.loads(text, parse_float=Decimal)
        if isinstance(records, dict):
            records = [records]
        names = list(dict.fromkeys(key for row in records for key in row))
    else:
        raise Invalid("Select a CSV or flat JSON dataset.")
    if not records or not names:
        raise Invalid("The dataset needs at least one record and one column.")
    if len(records) * len(names) > 1_500_000:
        raise Invalid(
            "Select a smaller table. Privacy analysis supports up to 1.5 million cells."
        )
    headings = [label(name, 120) for name in names]
    if len(set(headings)) != len(headings):
        raise Invalid("Column names must remain distinct after trimming.")
    if kind == "JSON":
        records = ([row.get(key) for key in names] for row in records)
    return Table(headings, [tuple(map(cell, row)) for row in records])


def numeric(value):
    return bool(re.fullmatch(r"[+-]?[0-9]{1,16}(?:\.[0-9]{1,10})?", value.strip()))


def iso(value):
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    return None


def summary(values, categorical=False):
    observed = [v for v in values if v is not None]
    distinct = len(set(observed))
    result = {
        "missing": len(values) - len(observed),
        "distinct": distinct,
        "cardinality": distinct / len(observed) if observed else None,
        "type": "Empty",
    }
    if observed:
        if categorical:
            result.update(type="Categorical")
        elif all(map(numeric, observed)):
            nums = list(map(float, observed))
            result.update(
                type="Numeric",
                minimum=min(nums),
                maximum=max(nums),
                mean=fmean(nums),
                sd=pstdev(nums),
            )
        elif all(map(iso, observed)):
            result.update(type="Date", minimum=min(observed), maximum=max(observed))
        else:
            result.update(type="Categorical")
    return result


def suggest(name, values, dtype):
    # Normalise common snake_case, camelCase and punctuation variants for matching only.
    key = re.sub(
        r"[^a-z0-9]+", " ", re.sub(r"([a-z])([A-Z])", r"\1 \2", name).lower()
    ).strip()

    def match(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", key)

    if match(
        r"name|full ?name|first ?name|last ?name|surname|patient ?name|e ?mail|phone(?:number)?|mobile(?:number)?|telephone(?:number)?|contact|address|street|id|identifier|(?:patient|study|subject|hospital|national|participant|record|customer|user|person)id|mrn|medical ?record(?: ?number)?|record number|patient (?:no|number)|uhid|ssn|aadhaar|aadhar|passport|pan number|abha|social security|account number"
    ):
        return "Direct", "Remove", "Identifier in heading"
    if any("@" in v and re.search(r"[^\s@]@[^\s@]+\.[^\s@]", v) for v in values if v):
        return "Direct", "Remove", "Email pattern"
    if any(
        re.fullmatch(r"\+?[\d ().-]{10,22}", v.strip())
        and 10 <= sum(c.isdigit() for c in v) <= 15
        for v in values
        if v
    ):
        return "Direct", "Remove", "Possible telephone number"
    if match(r"dob|birth ?date|date ?of ?birth|birthday"):
        return "Quasi", "Age band", "Birth date"
    if match(r"zip(?: ?code)?|postal(?: ?code)?|post ?code|pin(?: ?code)?"):
        return "Quasi", "Prefix", "Postal geography"
    if match(r"age|years old"):
        return "Quasi", "Interval" if dtype == "Numeric" else "Keep", "Age"
    if match(
        r"gender|sex|race|ethnicity|city|state|county|district|region|location|country|village|town|geography|latitude|longitude|occupation|nationality|cohort|group|marital status"
    ):
        return "Quasi", "Keep", "Demographic or geographic field"
    if dtype == "Date" or match(r"date|timestamp"):
        return "Quasi", "Year", "Date field"
    if match(
        r"diagnos(?:is|es|tic)|dx|icd\d*|disease|bmi|body mass index|condition|lab(?:oratory)?|result|test|glucose|blood|hba1c|hemoglobin|haemoglobin|cholesterol|creatinine|bp|systolic|diastolic|treatment|medication|medicine|drug|therapy|procedure|symptom|clinical|outcome|allergy|allergies|prescription|hiv|cancer|weight|height"
    ):
        return "Sensitive", "Keep", "Clinical heading"
    return "Review", "Remove", "Unrecognised field — classify before use"


def preview(table):
    return [[v[:70] if v else None for v in row] for row in table.rows[:5]]


def profile(table):
    columns = []
    for i, name in enumerate(table.names):
        values = [r[i] for r in table.rows]
        stats = summary(values)
        role, method, reason = suggest(name, values, stats["type"])
        if method == "Prefix" or role == "Direct":
            stats = summary(values, categorical=True)
        columns.append(
            dict(name=name, role=role, method=method, reason=reason, **stats)
        )
    return {
        "rows": len(table.rows),
        "columns": columns,
        "duplicates": len(table.rows) - len(Counter(table.rows)),
        "missing": sum(c["missing"] for c in columns),
        "preview": preview(table),
    }
