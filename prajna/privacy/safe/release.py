"""Build new collection Bundles from released values only, never patch raw JSON."""

import hashlib
import hmac
import json
from uuid import UUID

from .cohort import check
from .documents import SCT


def identifier(token, kind):
    return str(
        UUID(
            bytes=hmac.digest(bytes.fromhex(token), kind.encode(), "sha256")[:16],
            version=4,
        )
    )


def bundle(output, format, plan):
    check(
        format in ("STU3", "DSTU2")
        and plan["pseudonym"]
        and "record_token" in output.names,
        "FHIR export needs a FHIR source and pseudonymisation.",
    )
    entries = []
    link = "patient" if format == "DSTU2" else "subject"
    released = [r["method"] for r in plan["rules"] if r["method"] != "Remove"]
    methods = dict(zip(output.names[:-1], released, strict=True))
    for row in output.rows:
        values = dict(zip(output.names, row, strict=True))
        token = values["record_token"]
        patient = {"resourceType": "Patient", "id": identifier(token, "Patient")}
        ref = "urn:uuid:" + patient["id"]
        if values.get("gender") in ("male", "female", "other", "unknown"):
            patient["gender"] = values["gender"]
        if values.get("birth_date") and methods["birth_date"] in ("Keep", "Year"):
            patient["birthDate"] = values["birth_date"]
        address = {
            k: values[n]
            for k, n in (("state", "state"), ("postalCode", "postal_code"))
            if values.get(n) and methods[n] == "Keep"
        }
        if address:
            patient["address"] = [address]
        entries.append({"fullUrl": ref, "resource": patient})
        if values.get("first_condition"):
            condition = {
                "resourceType": "Condition",
                "id": identifier(token, "Condition"),
                link: {"reference": ref},
                "code": {
                    "coding": [{"system": SCT, "code": values["first_condition"]}]
                },
            }
            entries.append(
                {"fullUrl": "urn:uuid:" + condition["id"], "resource": condition}
            )
    urls = {e["fullUrl"] for e in entries}
    check(
        entries and len(urls) == len(entries),
        "FHIR release has missing or duplicate IDs.",
    )
    patients = {
        e["fullUrl"] for e in entries if e["resource"]["resourceType"] == "Patient"
    }
    check(
        all(
            e["resource"][link]["reference"] in patients
            for e in entries
            if e["resource"]["resourceType"] == "Condition"
        ),
        "FHIR reference validation failed.",
    )
    return json.dumps(
        {"resourceType": "Bundle", "type": "collection", "entry": entries},
        allow_nan=False,
    ).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()
