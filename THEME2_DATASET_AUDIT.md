# PRAJÑA UNDERSTAND · Theme 2 dataset audit

18 December 2026 · Audit only · [Aggregate evidence](PMC_AUDIT.json) · [Data dictionary](THEME2_DATA_DICTIONARY.md) · [Proposed plan](THEME2_IMPLEMENTATION_PLAN.md)

**The two inventories account for 29,368 WebP file entries. No separate case narratives, caption tables or other metadata files are listed.** This supports an image inventory and candidate figure grouping. Clinical interpretation and confirmed image-to-case links require matching source material.

## Evidence and scope

The supplied local audit reports that both ZIPs exist and passed integrity checks. I parsed the JSON, reconciled both counts against the listed directories, validated the digest strings and analysed all disclosed sample paths. The input does not include per-member hashes, a full filename list or the integrity test method.

The ZIP bytes were unavailable in this cloud session. I could not repeat integrity checks or independently calculate the archive hashes. The source timestamp has no timezone. The [repository copy](PMC_AUDIT.json) preserves the reported measurements, identifies the uploaded JSON by its SHA-256 and adds derived counts. Personal filesystem paths and individual filenames have been excluded. The uploaded source remains unchanged.

| Inventory measure | PMC3.zip | PMC4.zip | Total |
| --- | ---: | ---: | ---: |
| Local integrity result | PASS | PASS | 2 reported passes |
| ZIP bytes | 306,922,718 | 323,335,697 | 630,258,415 |
| Declared uncompressed bytes | 304,494,118 | 320,253,784 | 624,747,902 |
| ZIP entries | 13,187 | 16,203 | 29,390 |
| Directory entries accounted for | 11 | 11 | 22 |
| Files with .webp suffix | 13,176 | 16,192 | **29,368** |
| Other file entries reported | 0 | 0 | 0 |
| Sample image filenames disclosed | 19 | 19 | 38 |

The inventory lists one root and ten subdirectories per ZIP. Subtracting the directories leaves exactly the reported WebP counts. No entries remain for JSON, XML, CSV, TXT, PDF or other standalone files. Companion data elsewhere, text in pixels and embedded metadata remain possible. The ZIPs together are 5,510,513 bytes larger than the declared member payload. Container overhead can produce this result with pre-compressed images.

### SHA-256 values from the uploaded inventory

| Archive | Reported SHA-256 |
| --- | --- |
| PMC3.zip | `9eef5ce003b7f695ede9969171ce8a7349005a96ddef43bdc54c304e170aac63` |
| PMC4.zip | `52183f2de7050651d97e7a282441e638c004b5a1cbcd91c78a48c61dc130c7f2` |

The digests are distinct and correctly formatted. They identify the reported archive versions. They cannot establish that the two archives contain disjoint images or independently establish provenance.

## Layout and filename evidence

- PMC3.zip lists root PMC3 with subfolders PMC30 through PMC39. All 19 sample image names came from PMC37.
- PMC4.zip lists root PMC4 with subfolders PMC40 through PMC49. All 19 sample image names came from PMC48.
- Each sampled name begins with a PMC-style numeric prefix consistent with its folder. The middle portion resembles a source figure name. It is followed by a single letter or “undivided” and two numeric tokens. The [dictionary](THEME2_DATA_DICTIONARY.md) explains the parsing rule and ambiguities.

| Filename observations, sample only | PMC3 | PMC4 | Combined |
| --- | ---: | ---: | ---: |
| Distinct filenames | 19 | 19 | 38 |
| Distinct PMC-style prefixes | 17 | 19 | **36** |
| Distinct prefix and middle-stem pairs | 18 | 19 | **37** |
| Single-letter marker | 13 | 7 | 20 |
| Undivided marker | 6 | 12 | 18 |
| Middle stem contains an underscore | 3 | 0 | 3 |
| Letter marker followed by 1 and 1 | 2 | 0 | 2 |

One sampled prefix occurs with two different figure stems. Another occurs with two files sharing a stem and different letter markers. A prefix alone is unsuitable as an image key. Dropping similar filenames could discard distinct panels. The sample covers two of twenty subfolders and cannot support a population estimate.

## Remaining uncertainties

| Question | Conclusion |
| --- | --- |
| How many articles or cases? | Unknown. The 36 distinct prefixes are sample observations only. A publication can contain several patients, no patient or several figures. |
| How many medical images? | There are 29,368 WebP entries by extension. Unique payloads, decodability, medical content, modality, anatomy, panel boundaries and pixel annotations remain unverified. No pixels were included in the JSON. |
| How many captions or metadata records? | No standalone caption, article, case or metadata files appear in the inventories. The caption count itself is unknown. No embedded metadata was inspected. |
| Are there duplicates? | All 38 sampled filenames are distinct. Full path collisions, exact byte duplicates and near duplicates require additional evidence. Repeated prefixes are not duplicate evidence. |
| Can cases and images be linked? | The names support candidate article and figure groupings. No verified case ID or case-to-image mapping is supplied. Confirm against an authorised matching release. |
| Are there orphan images or captions? | Indeterminate. There is no complete reference inventory to compare. A missing manifest does not make every image an orphan. |
| Can we report retrieval accuracy? | No. Neither independent relevance judgements nor verified cross-modal pairs are present. |

## Priority evidence to obtain

1. **Request the matching authorised companion data.** The key items are article identifiers, case IDs and narrative boundaries, figure or panel identifiers, exact image filenames or asset keys, caption text and links between cases and figures. Check the release version, permitted use and any modality or anatomy labels. Confirm the source collection before relying on a MultiCaRe-specific convention.
2. For archive-wide structural counts, the optional standalone PMC_WEBP_CHECK.py supplied separately checks the reported sizes and hashes before opening ZIP directories. It reads members in bounded blocks, checks CRCs and before/after hashes, counts exact duplicate bytes, PMC-style prefixes, tentative figure groups and WebP header and metadata-chunk indicators. It writes aggregate JSON only. This helper was tested with small fixtures. No source images were processed here. A header check cannot verify pixel content.
3. Review a local sample across all twenty folders, including both marker types and parse exceptions, after confirming rights. Inspect without exposing identifiable pixels or text. Only then label visual categories and assess whether any AI model is appropriate.

No application code, database schema, models, datasets or tests were changed in this audit. No commit or push was made. Implementation awaits approval.

## Regression evidence

The existing suite ran again on 18 December 2026 in the connected Linux x86-64 environment using CPython 3.11.18, pytest 9.2.0 and the four original Synthea archives. The JUnit summary recorded **311 passed, 0 failed, 0 errors, 0 skipped**. The pytest console reported 206.09 seconds.

| Module | Passed |
| --- | ---: |
| Chromium integration | 23 |
| Clinical | 22 |
| Knowledge | 25 |
| Privacy | 61 |
| Refinery | 87 |
| SAFE | 26 |
| Store | 27 |
| Vision | 40 |

The 23 browser tests include the two SAFE browser flows. All four SAFE archive acceptance cases passed. No regression was observed in the tested workflows. This is application regression evidence only. The Linux tests did not process PMC3.zip or PMC4.zip and do not establish Mac compatibility.
