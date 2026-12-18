"""Read patient keys first, then stream every table and count verifiable relationships."""

import csv
import hashlib
import io
import re
from collections import Counter
from pathlib import PurePosixPath

from ..profile import numeric, suggest
from .cohort import MAX_PATIENTS, check, day, demographics, event

TABLES = {
    "patients",
    "conditions",
    "encounters",
    "claims",
    "claims_transactions",
    "observations",
    "medications",
    "procedures",
    "allergies",
    "careplans",
    "devices",
    "imaging_studies",
    "immunizations",
    "organizations",
    "payer_transitions",
    "payers",
    "providers",
    "supplies",
}
RELATED = {"conditions", "encounters", "observations", "medications", "procedures"}
DIRECT = {
    "FIRST",
    "LAST",
    "MIDDLE",
    "MAIDEN",
    "PREFIX",
    "SUFFIX",
    "PATIENT",
    "PATIENTID",
    "DRIVERS",
    "PASSPORT",
    "SSN",
    "ID",
    "UDI",
    "NAME",
    "ADDRESS",
    "PHONE",
    "NPI",
    "PROVIDER",
    "ORGANIZATION",
    "PAYER",
    "SECONDARY_PAYER",
    "ENCOUNTER",
    "OWNER_NAME",
}
GEO = {
    "RACE",
    "ETHNICITY",
    "ZIP",
    "FIPS",
    "GENDER",
    "LAT",
    "LON",
    "BIRTHPLACE",
    "CITY",
    "STATE",
    "COUNTY",
    "MARITAL",
}
PATTERNS = re.compile(
    r"\b\d{3}-\d\d-\d{4}\b|[^\s@]+@[^\s@]+\.[^\s@]+|^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$",
    re.IGNORECASE,
)


def classify(n, pattern):
    if n in DIRECT or n.endswith(("ID", "_UID")):
        return "Direct", "High", "Identifier, identity field or link key"
    if pattern:
        return "Direct", "Medium", "Identifier pattern in sampled values"
    if n in GEO or "DATE" in n or n in ("START", "STOP"):
        return "Quasi", "High", "Demographic, date or location"
    if re.search(
        "DIAGNOSIS|PROCEDURE|CODE|DESCRIPTION|VALUE|COST|PAYMENT|EXPENSE|ALLERGY|REASON|REACTION|SEVERITY|INCOME",
        n,
    ):
        return "Sensitive", "Medium", "Clinical or financial field"
    role, _, why = suggest(n, [], "")
    return role, "Low" if role == "Review" else "Medium", why


def read_csv(z, members, c):
    tables = {}
    for pos, m in enumerate(members):
        name = PurePosixPath(m.filename).stem.lower()
        check(
            name in TABLES and name not in tables,
            "Expected unique Synthea CSV table names.",
        )
        tables[name] = (pos, m)
    check("patients" in tables, "The archive needs patients.csv.")
    people = {}
    for name in sorted(tables, key=lambda n: n != "patients"):
        pos, m = tables[name]
        with z.open(m) as f:
            stream = csv.reader(
                io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), strict=True
            )
            head = [k.strip().upper() for k in next(stream, [])]
            check(
                0 < len(head) <= 100
                and len(set(head)) == len(head)
                and all(re.fullmatch("[A-Z][A-Z0-9_]{0,63}", k) for k in head),
                "Invalid CSV headings.",
            )
            check(name != "patients" or "ID" in head, "Missing patient primary key.")
            nulls = Counter()
            types = [set() for _ in head]
            patterns = set()
            duplicates = set()
            repeated = 0
            c.inventory[name] = 0
            for i, values in enumerate(stream, 1):
                check(i <= 500000, "CSV table exceeds 500,000 rows.")
                if len(values) != len(head):
                    c.issues["Malformed CSV rows skipped"] += 1
                    continue
                if i % 20000 == 0:
                    yield
                digest = hashlib.sha256(repr(values).encode()).digest()
                repeated += digest in duplicates
                duplicates.add(digest)
                d = dict(zip(head, values, strict=True))
                c.inventory[name] += 1
                c.records += 1
                for j, v in enumerate(values):
                    if not v.strip():
                        nulls[j] += 1
                    elif i <= 500:
                        if PATTERNS.search(v[:200]):
                            patterns.add(j)
                        types[j].add(
                            "Number" if numeric(v) else "Date" if day(v) else "Text"
                        )
                if name == "patients":
                    pid = d["ID"]
                    check(
                        pid.strip() and pid not in people,
                        "Missing or duplicate patient key. Resolve the CSV before processing.",
                    )
                    check(len(people) < MAX_PATIENTS and len(pid) <= 120)
                    row = demographics(
                        d.get("BIRTHDATE"),
                        d.get("GENDER"),
                        d.get("ZIP"),
                        d.get("STATE"),
                        {
                            "patient_id": True,
                            "patient_name": d.get("FIRST")
                            or d.get("LAST")
                            or d.get("MAIDEN"),
                            "national_id": d.get("SSN"),
                            "passport": d.get("PASSPORT"),
                            "drivers_license": d.get("DRIVERS"),
                            "street_address": d.get("ADDRESS"),
                            "telecom": d.get("PHONE") or d.get("EMAIL"),
                        },
                    )
                    people[pid] = (i, row)
                elif "PATIENT" in d or "PATIENTID" in d:
                    key = d.get("PATIENT", d.get("PATIENTID"))
                    if key not in people:
                        c.issues["Unresolved patient links excluded"] += 1
                        continue
                    c.links["Verified patient foreign keys"] += 1
                    if name in RELATED:
                        value = (
                            d.get("START")
                            if name == "encounters"
                            else d.get("CODE")
                            if name == "conditions"
                            and d.get("SYSTEM")
                            in ("http://snomed.info/sct", "SNOMED-CT", "SNOMED CT")
                            else None
                        )
                        event(people[key][1], name, value)
            c.metadata["Duplicate CSV rows (included)"] += repeated
            for j, k in enumerate(head):
                c.schema.append(
                    [
                        name,
                        k,
                        " / ".join(sorted(types[j])) or "No sample",
                        nulls[j],
                        *classify(k, j in patterns),
                    ]
                )
        yield
    for idx, row in people.values():
        c.add(row, tables["patients"][0], idx, RELATED & tables.keys())
