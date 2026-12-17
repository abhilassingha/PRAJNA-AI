"""Conservative English mention extraction. Every entity points back into the input."""

import itertools
import json
import re
from datetime import UTC, datetime

from prajna.validation import Invalid

SCHEMA = """
CREATE TABLE IF NOT EXISTS clinical_reviews (
 dataset TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE,
 annotations TEXT NOT NULL, updated TEXT NOT NULL
);
"""

TERMS = {
    "Symptom": """fever|cough|dry cough|productive cough|dyspnea|dyspnoea|shortness of breath|breathlessness|wheezing|chest pain|pain|headache|fatigue|nausea|vomiting|dizziness|syncope|palpitations|abdominal pain|rash|diarrhea|diarrhoea|constipation|edema|oedema|swelling|chills|weight loss|sore throat|back pain|weakness|hemoptysis|haemoptysis|dysuria|blurred vision|joint pain|painful urination|anxiety|seizure|confusion""",
    "Disease": """asthma|diabetes|diabetes mellitus|type 1 diabetes|type 2 diabetes|type 2 diabetes mellitus|type 1 diabetes mellitus|t2dm|hypertension|high blood pressure|htn|pneumonia|anemia|anaemia|copd|chronic obstructive pulmonary disease|myocardial infarction|heart attack|heart failure|coronary artery disease|atrial fibrillation|stroke|chronic kidney disease|ckd|acute kidney injury|acute coronary syndrome|pulmonary embolism|deep vein thrombosis|tuberculosis|infection|covid-19|influenza|uti|urinary tract infection|appendicitis|fracture|cancer|breast cancer|lung cancer|migraine|epilepsy|sepsis|hyperlipidemia|hypothyroidism|obesity|arthritis|hepatitis|angina""",
    "Medication": """metformin|insulin|atorvastatin|aspirin|lisinopril|amlodipine|losartan|paracetamol|acetaminophen|ibuprofen|salbutamol|albuterol|amoxicillin|azithromycin|ceftriaxone|warfarin|heparin|clopidogrel|furosemide|omeprazole|prednisone|prednisolone|levothyroxine|metoprolol|ramipril|doxycycline|amoxicillin-clavulanate|nitroglycerin|pantoprazole|ondansetron|morphine|antibiotics""",
    "Investigation": """ecg|ekg|electrocardiogram|echocardiogram|cbc|complete blood count|blood test|blood culture|blood glucose|glucose|blood pressure|hemoglobin|haemoglobin|hba1c|troponin|creatinine|serum creatinine|crp|urinalysis|chest x-ray|x-ray|xray|chest xray|ct|ct scan|mri|ultrasound|chest ct|lipid profile|liver function tests|renal function tests|spirometry|d-dimer|pcr|angiography|oxygen saturation|spo2""",
    "Procedure": """appendectomy|cholecystectomy|angioplasty|coronary artery bypass grafting|cabg|surgery|biopsy|endoscopy|colonoscopy|intubation|dialysis|hemodialysis|transfusion|blood transfusion|laparotomy|laparoscopy|stent placement|cesarean section|catheterization|knee replacement|lumbar puncture|mastectomy|hysterectomy|resection""",
    "Anatomy": """heart|lung|lungs|left lung|right lung|kidney|kidneys|liver|chest|abdomen|brain|head|spine|arm|leg|left leg|right leg|knee|left knee|right knee|neck|shoulder|breast|stomach|pancreas|colon|bladder|thyroid|hip|wrist|ankle|coronary artery|left ventricle|right lower lobe|left lower lobe|skin|foot|hand|eye|throat""",
}
LOOKUP = {term: cat for cat, terms in TERMS.items() for term in terms.split("|")}
ENTITY = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(LOOKUP, key=len, reverse=True))) + r")\b",
    re.IGNORECASE,
)
ASSERTIONS = ("Positive", "Negative", "Uncertain", "Historical")
CUES = {
    "Negative": r"no(?: (?:evidence|history|signs) of)?|does not (?:have|report|take)|not (?:currently )?taking|(?:denies|denied)(?: (?:any )?history of)?|without|negative for|absence of|ruled out|free of",
    "Uncertain": r"suggests|possible|possibly|probable|suspected|suspect|likely|may have|might have|may represent|could represent|concern for|consider|rule out|cannot exclude|cannot rule out|not ruled out|cannot be ruled out|suggestive of|query|question of|plan for|planned|pending|unlikely",
    "Historical": r"history of|past medical history|pmh|hx of|previous(?:ly)?|prior|past|remote|status post|resolved|underwent|s/p|family history",
    "Positive": r"reports|reported|presents with|has|currently|positive for|confirmed|diagnosed with|shows|revealed|started|taking|on examination",
}
MARKER = re.compile(
    r"\b(?:" + "|".join(f"(?P<{key}>{expr})" for key, expr in CUES.items()) + r")\b",
    re.IGNORECASE,
)
CLAUSE = re.compile(r"[^.;!?\n]+(?:\?|(?=[.;!\n]|$))")
BREAK = re.compile(r"\b(?:but|however|although|yet|now|today)\b", re.IGNORECASE)
LIMIT = 50000
MAX_ENTITIES = 500


def assertion(prefix, suffix):
    markers = list(MARKER.finditer(prefix))
    state = "Positive"
    previous = 0
    for cue in markers:
        # Keep the outer qualifier in "no prior ...", "denies taking ..."
        # or "possible history of ...". A finding or punctuation ends the pair.
        nested = (
            state in ("Negative", "Uncertain")
            and (
                cue.lastgroup == "Historical"
                or cue.group().lower() in ("taking", "currently")
            )
            and re.fullmatch(
                r"(?:\s+(?:a|any|known|of|the))*\s*",
                prefix[previous : cue.start()],
                re.IGNORECASE,
            )
        )
        if not nested:
            state = cue.lastgroup
        previous = cue.end()
    if re.match(
        r"\s*(?:(?:is|was|has been)\s+)?(?:not ruled out|cannot be excluded|cannot be ruled out|suspected|possible|unlikely|pending|\?)",
        suffix,
        re.IGNORECASE,
    ):
        return "Uncertain"
    if re.match(
        r"\s*(?:(?:is|was|has been)\s+)?(?:absent|not present|negative(?!\s+for\b)|ruled out|denied)\b",
        suffix,
        re.IGNORECASE,
    ):
        return "Negative"
    if re.match(
        r"\s*(?:(?:is|was)\s+)?(?:resolved|in the past|\d+ years ago)\b",
        suffix,
        re.IGNORECASE,
    ):
        return "Historical"
    return state


def extract(text):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > LIMIT
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", text)
    ):
        raise Invalid(
            "Use a non-empty clinical note of up to 50,000 characters without binary content."
        )
    mentions = []
    for sentence in CLAUSE.finditer(text):
        start = sentence.start()
        for end in [
            *(start + m.start() for m in BREAK.finditer(sentence.group())),
            sentence.end(),
        ]:
            clause = text[start:end]
            for m in ENTITY.finditer(clause):
                if len(mentions) >= MAX_ENTITIES:
                    raise Invalid("Over 500 mentions. Use a shorter note.")
                term = m.group()
                prefix = clause[: m.start()]
                suffix = clause[m.end() :]
                severity = re.search(
                    r"\b(mild|moderate|severe)\s+$", prefix, re.IGNORECASE
                )
                temporal = re.search(
                    r"\b(?:for|since) (?:\d+ (?:hours?|days?|weeks?|months?|years?)|yesterday|today|\d{4})\b",
                    suffix.split(",")[0],
                    re.IGNORECASE,
                )
                mentions.append(
                    {
                        "start": start + m.start(),
                        "end": start + m.end(),
                        "value": term,
                        "category": LOOKUP[term.lower()],
                        "assertion": assertion(prefix, suffix),
                        "evidence": clause[
                            max(0, m.start() - 140) : m.end() + 140
                        ].strip(),
                        "severity": severity.group(1) if severity else None,
                        "time": temporal.group()
                        if temporal and not ENTITY.search(suffix[: temporal.start()])
                        else None,
                    }
                )
            start = end
    return mentions


def relationships(text, entities):
    """Only connect adjacent mentions with literal link phrases. Preserve source order."""
    links = []
    for i, (a, b) in enumerate(itertools.pairwise(entities)):
        between = text[a["end"] : b["start"]].strip().lower()
        if not between or len(between) > 36 or "\n" in text[a["end"] : b["start"]]:
            continue
        pair = (a["category"], b["category"])
        if (
            pair[0] == "Medication"
            and pair[1] in ("Symptom", "Disease")
            and between in ("for", "to treat", "for treatment of")
        ):
            link = "Medication mentioned for"
        elif pair[1] == "Anatomy" and between in (
            "of",
            "of the",
            "in",
            "in the",
            "at",
            "over",
            "over the",
            "on",
            "on the",
        ):
            link = "Anatomical site"
        elif pair[0] == "Investigation" and between in (
            "shows",
            "showed",
            "suggests",
            "revealed",
            "negative for",
            "positive for",
            "confirmed",
            "to rule out",
        ):
            link = "Investigation and finding"
        else:
            continue
        links.append(
            {
                "from": i,
                "to": i + 1,
                "label": link,
                "evidence": text[a["start"] : b["end"]],
            }
        )
    return links


def review(text, annotations):
    original = extract(text)
    if annotations is None:
        return original
    if not isinstance(annotations, list) or len(annotations) > MAX_ENTITIES:
        raise Invalid("Review up to 500 mentions.")
    result = []
    previous = 0
    for item in annotations:
        if not isinstance(item, dict):
            raise Invalid("Invalid annotation.")
        a, b = item.get("start"), item.get("end")
        if (
            type(a) is not int
            or type(b) is not int
            or not previous <= a < b <= len(text)
            or b - a > 160
            or not text[a:b].strip()
            or not isinstance(item.get("category"), str)
            or item.get("category") not in TERMS
            or item.get("assertion") not in ASSERTIONS
        ):
            raise Invalid(
                "Select a non-overlapping source phrase and check its category and assertion."
            )
        previous = b
        base = next((r for r in original if r["start"] == a and r["end"] == b), None)
        result.append(
            {
                **(
                    base
                    or {
                        "value": text[a:b],
                        "evidence": text[a:b],
                        "start": a,
                        "end": b,
                        "severity": None,
                        "time": None,
                    }
                ),
                "category": item["category"],
                "assertion": item["assertion"],
                "reviewed": True,
            }
        )
    return result


def note_request(store, command):
    key = command.get("id")
    save = command["action"] == "saveReview"
    with store.connection() as db:
        if key:
            row = db.execute(
                """SELECT content,annotations FROM datasets LEFT JOIN clinical_reviews ON dataset=id
                WHERE id=? AND kind='TXT'""",
                (key,),
            ).fetchone()
            if not row:
                raise Invalid("Choose an existing text file.")
            text = (
                row["content"]
                .decode("utf-8-sig")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
            saved = json.loads(row["annotations"]) if row["annotations"] else None
        else:
            text = command.get("text")
            saved = None
        annotations = command.get("annotations") if save else saved
        if save and not isinstance(annotations, list):
            raise Invalid("Supply valid reviewed mentions.")
        entities = review(text, annotations)
        if save and key:
            fields = [
                {k: row[k] for k in ("start", "end", "category", "assertion")}
                for row in entities
            ]
            db.execute(
                "INSERT OR REPLACE INTO clinical_reviews VALUES(?,?,?)",
                (key, json.dumps(fields), datetime.now(UTC).isoformat()),
            )
        return {
            "text": text,
            "entities": entities,
            "links": relationships(text, entities),
            "reviewed": annotations is not None,
            "saved": bool(key and annotations is not None),
        }
