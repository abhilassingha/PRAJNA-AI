# Theme 2 evaluation · 18 December 2026

## Scope

The [synthetic fixture](prajna/understand/demo.py) contains four short English narratives, each explicitly referencing one generated geometric figure. All four cases were indexed. The [retrieval test](tests/test_understand.py) assigns one intended case to each of four hand-written English queries. The same author constructed the fixtures and the questions. There was no training, held-out test split or blinded relevance assessment.

The experiment used the installed all-MiniLM-L6-v2 encoder in CPU mode and FAISS exact inner-product search on unit vectors. The system retained the higher score from the raw and synonym-normalised variants where applicable. Search was restricted to cases with a supported figure association. Opening the result follows the stored mapping. The image pixels have no influence on similarity.

| Query | Expected case | First returned | Cosine | Linked illustration | Fields with exact evidence |
| --- | --- | --- | ---: | --- | ---: |
| wheezing and difficulty breathing | airway | airway | 0.6417 | Figure 1 | 5 |
| vomiting and abdominal pain | abdomen | abdomen | 0.6683 | Figure 2 | 5 |
| high blood sugar with tiredness | glucose | glucose | 0.6191 | Figure 3 | 4 |
| swollen painful knee | joint | joint | 0.6716 | Figure 4 | 2 |

All four first results matched the intended synthetic case. All four passages reproduced their recorded source ranges. Each figure returned to the intended case. All 16 populated field values were substrings of their evidence, and the evidence matched the original source offsets. The remaining four fields were exported as “Not stated”. Exact copying alone cannot establish clinical correctness.

The negative checks include an incorrect article, conflicting or absent figure references, competing claims, missing captions, truncated companions, duplicate paths, and invalid images. A source identifier or caption alone cannot enable retrieval. The app does not independently verify human attestations.

## What remains unevaluated

- Real PMC image decoding, narrative availability, coverage, medical image categories, caption fidelity, linkage accuracy and retrieval quality.
- Clinical assertion or form accuracy, image interpretation, visual similarity, calibration, lesion localisation, diagnostic or therapeutic use.
- Full FHIR conformance, real-world privacy protections and performance on an 8 GB M3.

Before any dataset-level evaluation, obtain the authorised matching release and mapping documentation. Review examples in each folder, verify case boundaries and multi-panel mappings, group article versions and duplicate assets together, and create independent relevance judgements. Measure correct and incorrect links plus unresolved records separately. Evaluate retrieval against a held-out case set with enough alternatives for the chosen rank cutoff. No PMC Recall@10 or diagnostic result is reported.
