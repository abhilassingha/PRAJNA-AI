# PRAJÑA UNDERSTAND · Real-data gap analysis

18 December 2026 · [Readiness decision](THEME2_REAL_DATA_READINESS.md) · [Validation checklist](THEME2_VALIDATION_CHECKLIST.md)

**The main risk is assigning the wrong figure to a case.** The application checks the structure of a supplied mapping. It relies on the provider or reviewer to establish the truth of that mapping. The image archives alone cannot do this.

## What to obtain from the authorised data provider

| Evidence to request | Why it matters |
| --- | --- |
| Matching dataset release ID, rights and permitted uses, archive digests, inventory, data dictionary and stated coverage | Distinguishes a complete release from a subset. Record the version of every sidecar. |
| Article table with canonical PMCID, stable publication version, source locator and correction or retraction status where available | Resolves article identity across files and revisions. A DOI or PMID needs an independently verified crosswalk to the PMCID. |
| Explicit case boundaries, stable non-identifying case key, parent article key, verbatim narrative and original section or character locator | Separates patients in multi-case articles. Exclude general discussion and cases without a defensible boundary. The application expects pre-segmented text. |
| Asset table containing archive name, exact internal path, source image key, article key, figure ID, panel ID or undivided status, crop provenance and preferably member SHA-256 | Separates a whole figure from its panels, variants and repeated bytes. Preserve the official figure number separately from the filename stem. |
| Source captions, figure and panel labels, literal case-text references, explicit case–figure–panel associations and their provenance | Establishes who the image concerns. A caption, matching article or proximity to a case alone is insufficient. Identify shared figures and conflicting mappings. |
| Optional type, subtype and body-region values, controlled terminology and label provenance | Enables display of supplied annotations. No pixel classifier generates these fields. |
| Independent reviewer decisions, excluded or ambiguous records and relevance judgements for evaluation | Enables an audit of wrong-case links, coverage, missed links and search relevance. Keep these decisions independent of retrieval ranking. |

The previous inventory lists only WebP files. It does not supply these tables. No native publisher schema or conversion was verified. Keep a versioned crosswalk and provenance ledger outside the importer for fields it does not store. Do not send patient-level text or identifiable images in audit reports.

## Exact current input contract

The operator passes one explicit `--cases` file. The importer accepts UTF-8 JSON Lines up to 1 GiB, one case per line up to 512 KiB, with unique JSON keys. It does not discover narrative sidecars automatically. Other archive files are skipped. See [the synthetic format example](docs/understand.md#companion-data-contract) and [the parser](prajna/understand/corpus.py#L219).

| Field | Requirement |
| --- | --- |
| `case_id` | Globally unique within the release, 1–100 ASCII letters, digits, periods, underscores or hyphens. Use a project-local key. |
| `article` | Uppercase PMC followed by digits, up to 80 characters. No article table lookup. |
| `text` | Nonempty decoded case narrative, LF line endings, up to 50,000 Unicode characters, within the Clinical limit of 500 extracted mentions. Preserve offsets through any source conversion. |
| `figures` | Optional list of at most 100 claims per case. Text workflows can operate without it. |
| `figures[].archive`, `path` | Required per claim. Exact PMC3.zip or PMC4.zip basename and exact internal member path with forward slashes, up to 512 characters. |
| `figure` | Required to link. Exact middle filename stem, possibly containing underscores. The parser takes the first PMC token and splits off the final marker and two numeric tokens from the right. Marker accepts a single ASCII letter or lowercase “undivided”. The numeric tokens do not identify a case. |
| `reference` | Required to link. Up to 48 characters. Fig or Figure, optional period, whitespace and an alphanumeric label with optional internal hyphens or periods. The normalised string must occur literally with matching case and boundaries in the narrative. |
| `caption` | Required to link. Nonempty, single-line label up to 4,000 characters. A recognised leading figure number must agree with the reference. No caption-to-pixel or semantic check occurs. |
| `confirmed` | Must be JSON boolean true for an externally checked pairing. A string such as “true” fails the check. |
| `type`, `subtype`, `region` | Optional external labels. These and the figure stem use a 200-character limit. Labels are trimmed and Unicode-normalised. Preserve the verbatim originals separately. |

**Additional safeguards and their limits.** A decoded, unique member and exactly one claim for that archive and path are required. More than one claim is ambiguous, even for a legitimate shared figure. Truncating the companion disables every link. Missing claims remain unresolved unless the operator attests complete coverage for both full archives with `--complete`. Even then, an invalid, duplicate, ambiguous or unverified entry has its own status. Reconcile those separately. Missing-caption counts measure presence of any matched claim with a caption, including an unverified one. Unmatched references can be outside a sample. Repeated payloads count extra members with identical encoded bytes.

## Observed gaps and claim boundaries

| Priority | Evidence observed in this review | Consequence and acceptance condition |
| --- | --- | --- |
| Blocker for verified LINK | A synthetic panel A member paired to a B reference and B caption received `linked`. A separate stem suggesting figure 3 paired to reference 9 also received `linked`. Both were explicitly attested in the test. An unattested control stayed `unverified`. | The stem and article agree with the path, but the marker is not reconciled with the reference. Stem numbers have no documented official meaning. Reject inconsistent or undocumented mappings in an independent source check. Treat “Source-confirmed figures” in the UI as a companion attestation only. |
| Blocker for case relevance claims | A one-term query retrieved all three eligible test cases containing only a negated mention of that term. Cosines ranged from 0.6668 to 0.6795. | SEARCH ranks narrative similarity. Assertion filtering and clinical case matching are unverified. LINK limits results to mapped cases and follows a database association. It has no visual embedding, image similarity ranking or lesion localisation. |
| Blocker for reviewed clinical exports | In a synthetic case, saving an empty entity review left one source-worded diagnosis in FORM. | [FORM](prajna/understand/reading.py#L55) runs separate extraction rules. Removing a mention does not veto a field. Reconcile every field against the narrative and review. “Not stated” includes rule misses. Clinical JSON lacks case and release provenance. FORM is a local QuestionnaireResponse-shaped draft with custom fields. |
| Blocker for image export or medical AI claims | WebP display uses a PNG preview. The two downloaded JSON files contained no image or caption fields. | No dedicated figure export, image-bearing FHIR bundle, generated caption, modality prediction, diagnosis or pixel de-identification. The separate Vision workflow rejects WebP. |
| Operational | The source ZIP and path must remain accessible. Preview verifies the selected member digest. Index rebuilds create independent releases and review histories. | Test source relocation, stale browser state and recovery. Preserve reviewed releases and storage headroom. Incremental reads do not provide resumable updates. |
| Privacy | The local database records source paths, narratives and claims. Linked captions and filenames enter the private manifest. Exports can contain verbatim evidence. | Control access outside the app. Project deletion does not govern these separate indexes. Metadata stripping leaves burned-in content. Share only authorised aggregate results. |

These are engineering findings from code inspection and controlled inputs. No real PMC case error rate, patient-level performance or medical validation can be derived from them.
