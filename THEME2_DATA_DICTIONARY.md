# Theme 2 · data dictionary

[Dataset audit](THEME2_DATASET_AUDIT.md) · [Sanitised aggregate JSON](PMC_AUDIT.json) · [Implementation proposal](THEME2_IMPLEMENTATION_PLAN.md)

The observed input is a local **ZIP inventory**. The inventory does not identify its generating program. Its schema differs from the earlier cloud helper. No clinical schema can be inferred from a WebP filename.

## Uploaded JSON and sanitised copy

| Uploaded field | Type and interpretation | Treatment in the repository |
| --- | --- | --- |
| audit_time | Timestamp without UTC offset | Preserved as reported, with no timezone inference |
| archives | Array of two observations | Keyed by public ZIP name for comparison |
| file | ZIP basename | Kept as the archive key |
| path | Personal absolute filesystem location | Removed |
| exists | Availability at the time of the reported run | Retained. Does not establish availability on a different host |
| size_bytes | Bytes of the whole ZIP | Summed across both ZIPs |
| sha256 | 64 hexadecimal characters per archive | Recorded verbatim. Individual image digests are unavailable |
| zip_integrity | Reported result string | Both say PASS. Details of the test or tool are absent |
| entry_count | ZIP directory and file entries | Reconciled with extension totals and listed directory paths |
| file_types | Suffix-to-count mapping | Only .webp is present. Counts are based on filenames |
| total_uncompressed_bytes | Declared payload before ZIP compression | Includes encoded WebP files. Decoded pixel memory is a different quantity |
| sample_paths | 30 strings per archive, 11 directories and 19 filenames | Only aggregate features and subfolder labels are retained |

The repository's `input_json_sha256` identifies the original uploaded JSON. Its `combined` object sums counts or calculates the size of the union of the disclosed names, prefixes and pairs. It uses null for unmeasured concepts. A reported count of zero other file entries has a precise denominator. A null count of captions or cases means that the underlying units were not observed.

## Filename grammar observed in 38 samples

The following notation describes the sample without reproducing real filenames.

```text
<root>/<prefix-folder>/PMC<digits>_<source-stem>_<marker>_<n1>_<n2>.webp
```

| Component | Observation | Interpretation and constraints |
| --- | --- | --- |
| Root and folder | Roots PMC3 and PMC4. Ten numbered subfolders per root. Samples from PMC37 and PMC48. | Directory partition. It does not identify a patient, class or evaluation split. |
| PMC prefix | 36 distinct strings in the 38 filenames | Candidate publication key to compare with a manifest's PMCID. Do not treat it as PMID, DOI, case or patient ID. |
| Source stem | Mixed case, hyphens, numbers and sometimes underscores. Figure-like fragments vary. | Preserve the full stem. A prefix plus stem yields 37 candidate figure groups. External figure identifiers may differ. |
| Marker | 20 single letters, 18 literal “undivided” tokens | Possible panel or segmentation marker. Preserve case and original spelling. Neither a diagnostic label nor proof of a single image. |
| n1, n2 | Positive integers with n1 ≤ n2 in this sample | Retain as opaque tokens. Two letter-marked samples end in 1 and 1. Letter position and numeric position are not interchangeable. |
| .webp | Only reported file suffix | File format candidate. Confirm WebP container, dimensions, animation and decodability separately. |

**Parsing check.** Remove the final extension, split at the first underscore for the publication prefix, then split the remainder at its last three underscores. Preserve intervening underscores. Three sampled middle stems contain them. Splitting at every underscore and assuming fixed column positions would misparse those names. Retain unparsed filenames privately as exceptions. The 38 successful sample parses do not establish the archive-wide success rate.

## Linkage requirements

1. Identify an asset locally by archive digest and member ordinal. The original member path can be a lookup key after duplicate-path checks. Use a member digest to identify identical bytes. Keep source associations even for repeated content.
2. Match an authorised image manifest on exact image key or filename first. Check for ambiguous basenames. Use publication prefix and source stem as candidates for review, preserving panel distinctions.
3. Verify case links using explicit case IDs and article-scoped figure references. Keep article-only, case-specific, shared, conflicting and unresolved associations distinct.
4. Count orphan images or captions only after both sides are complete. Report duplicate filenames, duplicate bytes, multiple panels and repeated article IDs separately. Do not use one count as a substitute for another.

## Proposed internal fields for review

These are design candidates only. They are neither observed headers nor implemented tables. After access, record the actual member type, JSON path, XML namespace and element, or CSV column for each mapping. Preserve observed data types and identifier strings, including leading zeroes. No row-level examples belong in these reports.

| Candidate field | Type and scope | Meaning and checks |
| --- | --- | --- |
| `archive_sha256`, `member_ordinal` | Hex digest and zero-based integer | Immutable archive version and member position, including repeated names. Retain a member digest for content verification. |
| `record_locator` | Typed local reference | Row number, array position, XML element path or text range within this exact source version. |
| `article_key` | Local key with separately typed source IDs | Require documented identity. Preserve conflicts between repeated articles and revisions. |
| `case_key`, `article_key` | Case key and parent reference | Permit several cases per article. Without a case boundary, retain an article-level record with no case assignment. |
| `section`, `text_version`, `start`, `end` | Text locator and half-open Unicode offsets | Span must reproduce the same source substring. Track text normalisation and source mapping. Article sections do not imply PDF page numbers. |
| `mention_type`, `assertion`, `severity` | Categorical with nullable qualifiers | Distinguish symptoms, signs, diseases, drugs and procedures. Attribute a qualifier only when the wording and scope support it. Separate uncertain, hypothetical, historical and non-patient mentions. |
| `attribute`, `value`, `unit`, `state` | Repeated typed values | Age at the specified event, explicitly stated sex, diagnosis, symptom, treatment and outcome. Retain age ranges and units. Do not infer sex from a name, diagnosis from a medication, or outcome from silence. |
| `evidence_locator`, `review_state` | Source sentence reference and review state | Require an exact supporting sentence for every extracted claim. Preserve multiple sources and conflicting candidates. No invented quotation for missing data. |
| `figure_key`, `panel_key`, `caption_key` | Article-scoped references | A figure can have multiple panels, captions or representations. Distinguish full figures from derived crops. |
| `image_key`, `content_sha256` | Source asset identity and exact-byte digest | Several source references can point to identical bytes. Keep both source relationships. |
| `visual_type`, `region`, `label_source` | Nullable reviewed labels | Separate decoded file format, content class, modality and anatomy. Distinguish visual review, metadata, caption-derived suggestions and unknowns. |
| `link_scope`, `link_basis`, `resolution` | Relation with provenance | Distinguish article, case, figure and panel scopes. Keep verified, ambiguous, conflicting and unresolved links separate. |
| `model_version`, `index_version`, `split` | Version and evaluation partition | Record text normalisation, embedding model, corpus version and article-grouped evaluation split. |

## Nulls and counting rules

- **Unavailable** means the source cannot be read or has not been assessed. **Not stated** requires review of the relevant readable case. **Absent** requires explicit negation. **Conflicting** keeps separate evidence. Never use 0 for an unknown age or a missing count.
- Count distinct articles by confirmed identifier namespace, cases by confirmed case boundary and key, files by archive member, and byte-unique images by SHA-256 of validated image bytes. Report all four denominators. Do not total disjointness across ZIPs until overlap is measured.
- Inventory declared figure objects, full captions, panel captions and inline mentions separately. A single figure caption serving three panels counts once as a caption, with three possible associations.
- Measure missingness per applicable, successfully parsed record. Report parse exclusions separately. Count duplicate paths, duplicate content and repeated keys separately within each ZIP and across the pair.
- A confirmed orphan requires the relevant matching inventory to be complete. Use **unresolved** if a manifest is missing, a reference is external, or part of the corpus could not be read. Article-only matches are insufficient for case or panel attribution.

See the [dataset audit](THEME2_DATASET_AUDIT.md) for the inspection boundary and the [conditional plan](THEME2_IMPLEMENTATION_PLAN.md) for the next decision.
