"""Conservative English case rules. Every suggested field retains its source."""

import json
import re

from prajna.clinical import notes
from prajna.validation import Invalid

HYPOTHETICAL = re.compile(
    r"\b(if|unless|should (?:the patient|he|she)|in case of|would|in the event of|at risk (?:of|for))\b",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"[^.!?\n]+[.!?]*")
CAUTION = re.compile(
    r"\b(no|not|without|denied|denies|never|unlikely|suspected|probable|possibly|possible|potential|might|may|could|planned|pending|prior|previous|history|mother|father|family|brother|sister|daughter|son|differential|other patient|unknown|uncertain|unconfirmed|presumed|unavailable|excluded|rule[ds]? out|unclear)\b|\?",
    re.IGNORECASE,
)
RULES = {
    "age": r"(?:\b(?:a|an|the patient (?:is|was)|patient|age[: ]|aged)\s*|^)(\d{1,3})[ -]years?[ -]old\b|^age\s*:\s*(\d{1,3})\b",
    "sex": r"\b(?:sex\s*:\s*|\d{1,3}[ -]years?[ -]old\s+|the patient (?:is|was) (?:a )?)(male|female|intersex)\b",
    "diagnosis": r"\b(?:diagnosis\s*:|diagnosed with|diagnosis (?:of|was)|confirmed diagnosis of)\s*([^,;.?!]+)",
    "treatment": r"\b(?:treatment\s*:|treated with|underwent|received|started on)\s*([^,;.?!]+)",
    "outcome": r"\b(?:outcome\s*:\s*([^,;.?!]+)|(?:the patient|patient|he|she) (recovered|improved|died|survived|was discharged(?: home| in stable condition)?))\b",
}


def entities(text, edits=None):
    if edits is None:
        rows = notes.extract(text)
        for row in rows:
            left = re.split(
                r"[.;!?\n]|\b(?:but|however)\b",
                text[: row["start"]],
                flags=re.IGNORECASE,
            )[-1]
            if HYPOTHETICAL.search(left):
                row["assertion"] = "Hypothetical"
        return rows
    if not isinstance(edits, list) or any(not isinstance(e, dict) for e in edits):
        raise Invalid("Check review entries.")
    checked = notes.review(
        text,
        [
            dict(e, assertion="Uncertain")
            if e.get("assertion") == "Hypothetical"
            else e
            for e in edits
        ],
    )
    for e, row in zip(edits, checked, strict=True):
        row["assertion"] = e["assertion"]
    return checked


def form(text, mentions):
    fields = {name: [] for name in RULES}
    for sentence in SENTENCE.finditer(text):
        source = sentence.group().strip()
        if not source or CAUTION.search(source) or HYPOTHETICAL.search(source):
            continue
        offset = (
            sentence.start() + len(sentence.group()) - len(sentence.group().lstrip())
        )
        for name, rule in RULES.items():
            match = re.search(rule, source, re.IGNORECASE)
            if not match:
                continue
            value = next(v for v in match.groups() if v is not None).strip()
            if not value or len(value) > 160 or (name == "age" and int(value) > 125):
                continue
            if name in ("diagnosis", "treatment"):
                if (
                    name == "treatment"
                    and match.group().lower().startswith(("received", "underwent"))
                    and not any(
                        offset + match.start() <= e["start"] < offset + match.end()
                        and e["category"] in ("Medication", "Procedure")
                        for e in mentions
                    )
                ):
                    continue
                # Suppress suggestions when a reviewed mention in the field
                # carries a qualifier. Do not promote a drug to a diagnosis.
                if any(
                    offset + match.start() <= e["start"] < offset + match.end()
                    and e["assertion"] != "Positive"
                    and not (
                        name == "treatment"
                        and e["assertion"] == "Historical"
                        and match.group().lower().startswith("underwent")
                    )
                    for e in mentions
                ):
                    continue
                value = re.split(
                    r"\s+(?:and (?:was|then)|for|with subsequent|after|before|because|due to)\s+",
                    value,
                    flags=re.IGNORECASE,
                )[0]
            fields[name].append(
                {
                    "value": value,
                    "evidence": source,
                    "start": offset,
                    "end": offset + len(source),
                }
            )
    return fields


def read(db, key, edits=None):
    row = db.execute("SELECT * FROM narrative WHERE id=?", (key,)).fetchone()
    if not row:
        raise Invalid("Select an indexed case.")
    text = row["text"]
    if edits is None and row["review"] is not None:
        edits = json.loads(row["review"])
    rows = entities(text, edits)
    if edits is not None:
        annotations = [
            {k: r[k] for k in ("start", "end", "category", "assertion")} for r in rows
        ]
        if row["review"] != json.dumps(annotations):
            db.execute(
                "UPDATE narrative SET review=? WHERE id=?",
                (json.dumps(annotations), key),
            )
            db.commit()
    fields = form(text, rows)
    items = [
        {
            "linkId": k,
            "text": k.title(),
            "answer": [
                {
                    "valueString": e["value"],
                    "evidence": e["evidence"],
                    "start": e["start"],
                    "end": e["end"],
                }
                for e in values
            ]
            or [{"valueString": "Not stated"}],
        }
        for k, values in fields.items()
    ]
    export = {
        "resourceType": "QuestionnaireResponse",
        "status": "in-progress",
        "item": items,
        "caseId": key,
        "article": row["article"],
        "sourceLine": row["line"],
        "notice": "FHIR-shaped research draft with local evidence fields. No conformance or clinical validation.",
    }
    return {
        "id": key,
        "article": row["article"],
        "line": row["line"],
        "text": text,
        "entities": rows,
        "links": notes.relationships(text, rows),
        "reviewed": edits is not None,
        "fields": fields,
        "export": export,
        "figures": [
            dict(i)
            for i in db.execute(
                "SELECT id,figure,panel,reference,caption FROM mapped WHERE case_id=? ORDER BY id",
                (key,),
            )
        ],
    }
