"""Version-specific, single-patient Synthea Bundle and C-CDA adapters."""

import hashlib
import json
from collections import Counter

from defusedxml import ElementTree as xml

from prajna.validation import _object

from .cohort import COUNTS, check, day, demographics, event

TYPES = {
    "Patient",
    "Encounter",
    "Condition",
    "Observation",
    "Procedure",
    "Immunization",
    "CarePlan",
    "AllergyIntolerance",
    "DiagnosticReport",
    "Claim",
    "MedicationAdministration",
    "MedicationOrder",
    "MedicationRequest",
    "SupplyDelivery",
    "Device",
    "ImagingStudy",
    "ExplanationOfBenefit",
}
FHIR_FIELDS = {
    "Condition": "conditions",
    "Encounter": "encounters",
    "Procedure": "procedures",
    "Observation": "observations",
}
SECTIONS = {
    "11450-4": "conditions",
    "46240-8": "encounters",
    "47519-4": "procedures",
    "30954-2": "observations",
    "10160-0": "medications",
    "48765-2": "allergies",
    "8716-3": "vital signs",
    "11369-6": "immunizations",
    "18776-5": "care plan",
    "29762-2": "social history",
    "47420-5": "functional status",
}
SCT = "http://snomed.info/sct"


def references(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "reference" and isinstance(v, str):
                yield v
            elif isinstance(v, (list, dict)):
                yield from references(v)
    elif isinstance(node, list):
        for v in node:
            yield from references(v)


def first(items):
    return next(iter(items or []), {})


def fhir(raw, c):
    legacy = c.format == "DSTU2"
    bundle = json.loads(
        raw, object_pairs_hook=_object, parse_constant=lambda _: check(False)
    )
    check(
        bundle["resourceType"] == "Bundle"
        and bundle["type"] in ("transaction", "collection")
    )
    entries = bundle["entry"]
    check(isinstance(entries, list) and 0 < len(entries) <= 50000)
    resources = [e["resource"] for e in entries]
    aliases = {}
    types = Counter()
    links = Counter()
    meta = Counter()
    for i, (e, r) in enumerate(zip(entries, resources, strict=True)):
        typ = r["resourceType"]
        check(isinstance(typ, str))
        types[typ if typ in TYPES else "Other"] += 1
        check(typ != ("MedicationRequest" if legacy else "MedicationOrder"))
        for alias in (e.get("fullUrl"), typ + "/" + r["id"] if r.get("id") else None):
            if alias:
                check(isinstance(alias, str) and aliases.get(alias, i) == i)
                aliases[alias] = i
        for field in (
            "identifier",
            "name",
            "telecom",
            "address",
            "text",
            "extension",
            "contained",
        ):
            if r.get(field):
                meta["Resources with " + field] += 1
    check(types["Patient"] == 1)
    index = next(i for i, r in enumerate(resources) if r["resourceType"] == "Patient")
    patient = resources[index]
    name = first(patient.get("name"))
    if "family" in name:
        check(isinstance(name["family"], list if legacy else str))
    addr = first(patient.get("address"))
    check(patient.get("id") or entries[index].get("fullUrl"))
    flags = {
        "patient_id": True,
        "patient_name": bool(name),
        "telecom": bool(patient.get("telecom")),
        "street_address": bool(addr.get("line")),
    }
    for ident in patient.get("identifier", []):
        code = first(ident.get("type", {}).get("coding")).get("code")
        k = {
            "SB": "national_id",
            "SS": "national_id",
            "DL": "drivers_license",
            "PPN": "passport",
        }.get(code, "other_identifier")
        if ident.get("value"):
            flags[k] = True
    row = demographics(
        patient.get("birthDate"),
        patient.get("gender"),
        addr.get("postalCode"),
        addr.get("state"),
        flags,
    )
    kinds = {
        **FHIR_FIELDS,
        ("MedicationOrder" if legacy else "MedicationRequest"): "medications",
    }
    for r in resources:
        for ref in references(r):
            links[
                "In-bundle references"
                if ref in aliases
                else "External or unresolved references (omitted)"
            ] += 1
        typ = r["resourceType"]
        if typ not in kinds:
            continue
        field = (
            "patient"
            if legacy and typ in ("Condition", "Encounter", "MedicationOrder")
            else "subject"
        )
        check(field in r)
        if aliases.get(r[field].get("reference")) != index:
            links["Clinical rows without verified patient (omitted)"] += 1
            continue
        links["Verified clinical patient links"] += 1
        value = None
        if typ == "Condition":
            if r.get("verificationStatus") in ("refuted", "entered-in-error"):
                links["Excluded condition assertions"] += 1
                continue
            value = next(
                (
                    v.get("code")
                    for v in r.get("code", {}).get("coding", [])
                    if v.get("system") == SCT
                ),
                None,
            )
        if typ == "Encounter":
            value = r.get("period", {}).get("start")
        event(row, kinds[typ], value)
    key = patient.get("id") or entries[index]["fullUrl"]
    return row, index, COUNTS, types, links, meta, key


def ccda(raw):
    doc = xml.fromstring(
        raw, forbid_dtd=True, forbid_entities=True, forbid_external=True
    )
    ns = "{urn:hl7-org:v3}"
    check(doc.tag == ns + "ClinicalDocument")
    # Preserve namespace boundaries when following the supported paths.
    for node in doc.iter():
        if node.tag.startswith(ns):
            node.tag = node.tag[len(ns) :]
        else:
            node.tag = "_unsupported"
    patients = doc.findall("recordTarget/patientRole")
    check(len(patients) == 1)
    role = patients[0]
    pat = role.find("patient")
    check(pat is not None)

    def attr(root, path, key="value"):
        item = root.find(path)
        return item.get(key) if item is not None else None

    authority = attr(role, "id", "root")
    extension = attr(role, "id", "extension")
    key = json.dumps([authority, extension]) if authority or extension else None
    row = demographics(
        attr(pat, "birthTime"),
        attr(pat, "administrativeGenderCode", "code"),
        role.findtext("addr/postalCode"),
        role.findtext("addr/state"),
        {
            "patient_id": key,
            "patient_name": pat.find("name") is not None,
            "telecom": role.find("telecom") is not None,
            "street_address": role.find("addr/streetAddressLine") is not None,
            "other_identifier": len(role.findall("id")) > 1,
        },
    )
    types, links, meta = Counter(), Counter(), Counter()
    for tag in (
        "id",
        "title",
        "author",
        "custodian",
        "confidentialityCode",
        "templateId",
    ):
        if doc.find(tag) is not None:
            meta["Documents with " + tag] += 1
    issued = day(attr(doc, "effectiveTime"))
    if issued:
        meta["Document year " + issued[:4]] += 1
    for section in doc.findall(".//section"):
        kind = SECTIONS.get(attr(section, "code", "code"), "Other")
        types[kind] += 1
        entries = section.findall("entry")
        links["Section entries"] += len(entries)
        if kind not in COUNTS:
            continue
        for entry in entries:
            if any(item.get("negationInd") == "true" for item in entry.iter()):
                continue
            value = None
            if kind == "conditions":
                val = entry.find("act/entryRelationship/observation/value")
                if (
                    val is not None
                    and val.get("codeSystem") == "2.16.840.1.113883.6.96"
                ):
                    value = val.get("code")
            elif kind == "encounters":
                value = attr(entry, "encounter/effectiveTime/low") or attr(
                    entry, "encounter/effectiveTime"
                )
            event(row, kind, value)
    return (
        row,
        0,
        types.keys() & set(COUNTS),
        types,
        links,
        meta,
        key or hashlib.sha256(raw).hexdigest(),
    )


def document(raw, c, pos):
    try:
        is_xml = c.format == "C-CDA"
        row, index, available, types, links, meta, key = (
            ccda(raw) if is_xml else fhir(raw, c)
        )
        check(isinstance(key, str) and key.strip())
        identity = hashlib.sha256(key.encode()).digest()
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        UnicodeError,
        RecursionError,
        xml.ParseError,
        LookupError,
        OverflowError,
    ):
        c.issues["Malformed, unsafe or incompatible documents skipped"] += 1
        return
    if identity in c.seen:
        c.issues["Duplicate patient keys skipped"] += 1
        return
    c.seen.add(identity)
    c.add(row, pos, index, available)
    c.inventory.update(types)
    c.links.update(links)
    c.metadata.update(meta)
    c.records += 1 if is_xml else sum(types.values())
