"""A bounded patient projection. Raw direct fields become presence flags at the boundary."""

import re
from collections import Counter
from dataclasses import dataclass, field

from prajna.validation import Invalid

from ..profile import Table, iso

NAMES = {"CSV": "csv", "STU3": "fhir_stu3", "DSTU2": "fhir_dstu2", "C-CDA": "ccda"}
ARCHIVES = {k: f"synthea_sample_data_{v}_latest.zip" for k, v in NAMES.items()}
DIRECT = (
    "patient_id",
    "patient_name",
    "national_id",
    "passport",
    "drivers_license",
    "telecom",
    "street_address",
    "other_identifier",
)
QUASI = ("birth_date", "gender", "postal_code", "state", "first_encounter_date")
COUNTS = ("conditions", "encounters", "procedures", "observations", "medications")
SENSITIVE = ("first_condition", *COUNTS)
FIELDS = (*DIRECT, *QUASI, *SENSITIVE)
MAX_PATIENTS = 5000

# US Synthea samples may use a full name or postal abbreviation. Never pass
# unrecognised address text through to a release.
_STATES = dict(
    zip(
        [
            "AL",
            "AK",
            "AZ",
            "AR",
            "CA",
            "CO",
            "CT",
            "DE",
            "DC",
            "FL",
            "GA",
            "HI",
            "ID",
            "IL",
            "IN",
            "IA",
            "KS",
            "KY",
            "LA",
            "ME",
            "MD",
            "MA",
            "MI",
            "MN",
            "MS",
            "MO",
            "MT",
            "NE",
            "NV",
            "NH",
            "NJ",
            "NM",
            "NY",
            "NC",
            "ND",
            "OH",
            "OK",
            "OR",
            "PA",
            "RI",
            "SC",
            "SD",
            "TN",
            "TX",
            "UT",
            "VT",
            "VA",
            "WA",
            "WV",
            "WI",
            "WY",
        ],
        [
            "Alabama",
            "Alaska",
            "Arizona",
            "Arkansas",
            "California",
            "Colorado",
            "Connecticut",
            "Delaware",
            "District of Columbia",
            "Florida",
            "Georgia",
            "Hawaii",
            "Idaho",
            "Illinois",
            "Indiana",
            "Iowa",
            "Kansas",
            "Kentucky",
            "Louisiana",
            "Maine",
            "Maryland",
            "Massachusetts",
            "Michigan",
            "Minnesota",
            "Mississippi",
            "Missouri",
            "Montana",
            "Nebraska",
            "Nevada",
            "New Hampshire",
            "New Jersey",
            "New Mexico",
            "New York",
            "North Carolina",
            "North Dakota",
            "Ohio",
            "Oklahoma",
            "Oregon",
            "Pennsylvania",
            "Rhode Island",
            "South Carolina",
            "South Dakota",
            "Tennessee",
            "Texas",
            "Utah",
            "Vermont",
            "Virginia",
            "Washington",
            "West Virginia",
            "Wisconsin",
            "Wyoming",
        ],
        strict=True,
    )
)
US_CODES = {v.upper(): code for code, name in _STATES.items() for v in (code, name)}


def check(
    ok, message="Unsupported archive structure. Check the selected Synthea format."
):
    if not ok:
        raise Invalid(message)


def day(s):
    if not s:
        return None
    match = re.fullmatch(r"(\d{4})-?(\d\d)-?(\d\d)(?:[T ].*|\d{2,6}(?:[+-]\d{4})?)?", s)
    if match:
        v = "-".join(match.groups())
        if iso(v):
            return v
    return None


def demographics(birth, gender, postal, state, flags):
    row = {k: "present" if v else None for k, v in flags.items()}
    row["birth_date"] = day(birth)
    if gender and gender.lower() in (
        "male",
        "female",
        "other",
        "unknown",
        "m",
        "f",
        "un",
        "u",
        "o",
    ):
        row["gender"] = gender.lower()
    if postal and re.fullmatch(r"\d{3,5}(?:-\d{4})?", postal):
        row["postal_code"] = postal
    if state:
        row["state"] = US_CODES.get(state.strip().upper())
    return row


def event(row, kind, value=None):
    row[kind] = row.get(kind, 0) + 1
    if kind == "encounters":
        when = day(value)
        if when and when < row.get("first_encounter_date", "9999-12-31"):
            row["first_encounter_date"] = when
    if kind == "conditions" and value and re.fullmatch(r"\d{1,18}", value):
        row.setdefault("first_condition", value)


@dataclass
class Cohort:
    format: str
    digest: str
    size: int
    members: int
    rows: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    inventory: Counter = field(default_factory=Counter)
    issues: Counter = field(default_factory=Counter)
    links: Counter = field(default_factory=Counter)
    schema: list = field(default_factory=list)
    metadata: Counter = field(default_factory=Counter)
    seen: set = field(default_factory=set)
    records: int = 0

    def add(self, row, member, origin, available):
        check(
            len(self.rows) < MAX_PATIENTS,
            "Limit exceeded. Use at most 5,000 patient records.",
        )
        for col in available:
            row.setdefault(col, 0)
        self.rows.append(
            tuple(str(row[k]) if row.get(k) is not None else None for k in FIELDS)
        )
        self.sources.append((member, origin))

    def table(self):
        check(
            self.rows,
            "No usable patients. Check the selected format, archive and patient identifiers.",
        )
        return Table(list(FIELDS), self.rows)

    def summary(self):
        return {
            "format": self.format,
            "digest": self.digest,
            "bytes": self.size,
            "members": self.members,
            "patients": len(self.rows),
            "records": self.records,
            "inventory": dict(self.inventory),
            "issues": dict(self.issues),
            "links": dict(self.links),
            "schema": self.schema,
            "metadata": dict(self.metadata),
        }
