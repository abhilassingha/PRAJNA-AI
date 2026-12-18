# PRAJÑA UNDERSTAND · 24-hour proposal for the supplied inventory

**Audit only. No implementation has started.** The [local inventory](THEME2_DATASET_AUDIT.md) reports 29,368 WebP file entries. Its 38 sample names support candidate publication and figure groupings. There is no evidence of corresponding standalone narratives, case boundaries, captions or clinical labels in the archives.

## Recommended decision

First ask the organiser for the matching, authorised **article and case text, image-to-case mapping, figure captions and release documentation**. Check licence terms and a few exact matches before relying on a companion file. The local audit supports an image review workflow now. Keep clinical interpretation conditional on the joined data. Do not download a substitute dataset.

| Capability | Defensible with the current evidence | Additional evidence required |
| --- | --- | --- |
| READ | No source narratives to extract clinical facts from. | Case text with section boundaries and source locations |
| SEARCH | Search by exact filename, publication candidate, figure stem or reviewed tags once indexed. | Similar-case search needs case-level text or validated phenotype labels. Recall@10 needs relevance judgements. |
| FORM | File properties and reviewed visual labels only. | Evidence-backed clinical fields need patient-specific statements and validated case boundaries. |
| DESCRIBE | Feasible as a bounded viewer with manual type and region review if local decoding succeeds. | Image classification, region accuracy and caption comparisons need representative pixels, reference labels and captions. |
| LINK | Candidate file-to-publication and file-to-figure grouping. | Verified case and panel associations require a manifest or explicit article anchors. True image-text retrieval needs independent evaluation. |

## The WebP compatibility gap

PRAJÑA Vision currently filters extensions in both the browser and Python. A synthetic 64 × 64 lossless WebP decoded with the QA environment's Pillow 13.0.0 and libwebp 1.6.0. The same bytes supplied with a WebP filename to the existing Vision input validator were rejected. This verifies a format gap on Linux. No source image was decoded, and Mac WebP support has not been tested.

After approval, add a separate **view-only figure path** within the existing Clinical workspace. Reuse Vision's safety checks. Preserve aspect ratio and colour, reject corrupt and animated inputs, validate dimensions before full decode and strip metadata from previews. Flag potentially identifying pixels for private review. Do not rename files to bypass filters or allow archive figures to trigger chest scoring. A new model is unnecessary for this first milestone.

## Reuse map from the checked working tree

| Existing location | Verified behaviour | Proposed use or gap |
| --- | --- | --- |
| `app.py`, `ui/index.jsx`, `ui/clinical.jsx`, `ui/knowledge.jsx`, `ui/style.css` | Streamlit component commands, Preact routing and Clinical notes / Knowledge tabs, with shared navy and champagne-gold tokens | Add an approved case review view inside Clinical Intelligence, retaining existing navigation, progress and cancellation. Keep SAFE intact. |
| `prajna/clinical/notes.py` | English term and cue matching, source offsets, adjacent relationships, limited severity, source-bound review. Maximum 50,000 characters and 500 mentions per note. | Start with case sections. Maintain source offsets across segments. Extend the review vocabulary for signs, hypothetical statements and experiencer. A clipped clause is insufficient as a full evidence sentence. |
| `prajna/clinical/documents.py`, `knowledge.py`, `model.py` | PDF extraction and optional OCR, page-aware chunks of up to 210 tokens with 36-token overlap, checksum-verified local all-MiniLM-L6-v2, normalised 384-dimensional float32 embeddings, FAISS inner product. | Borrow tokenisation and ranking primitives. Use case-specific locators and a separate corpus scope. Current search rebuilds the index from SQLite on each query, filters matches and returns at most five passages. Build a versioned case index and rank distinct cases for evaluation. |
| `prajna/vision/images.py`, `service.py`, `model.py` | PNG, JPEG and selected DICOM handling. Preview and validation limits include 16 MiB and 16 megapixels. Existing research scoring is for frontal chest radiographs, with a separate phantom demo. | Reuse safe preview patterns for supported formats. The viewer expects a chosen modality. Unknown figures need a neutral viewer that disables scoring. No default chest classification or crop of figures. |
| `prajna/local_models.py` | Serialises model loading and evicts the previous network when switching. | Keep the text model resident during indexing. Do image review in another phase, without loading another large model. |
| `prajna/store.py`, `prajna/clinical/service.py`, `prajna/refinery/bridge.py` | SQLite transactions, foreign keys, project digests, reviewed annotations, passage provenance, explicit snapshot transfer and cancellation patterns. | Use additive, corpus-scoped relations if approved. Track member/record locators and link evidence. Avoid duplicating the archives as database blobs. Do not write case data into SAFE run history or the reference library. |
| `prajna/privacy/safe/ingest.py` | Synthea-only allowlists, archive limits, traversal checks, progress, and a 24 MiB in-memory ZIP input cap. | Reuse safety principles. Both uploads exceed that cap. Keep SAFE limits unchanged and use file-backed reads for large archives. |

## Conditional extensions when supporting data are supplied

1. **READ** — If English clinical narratives exist, identify diseases, symptoms, medications and procedures with the current rules. Audit objective signs separately. Positive, Negative, Uncertain and Historical are the present assertion classes. Conditional or hypothetical wording needs separate checks. Retain severity only when explicitly tied to a mention. Manually review negation, family history, hypothetical treatment and multiple patients. A mention is not a confirmed diagnosis.
2. **FORM** — Extract age with units and event, stated sex, diagnosis, symptoms, treatment and outcome. Link values to exact evidence sentences with offsets and source version. Use the [dictionary states](THEME2_DATA_DICTIONARY.md). Make suggestions reviewable. A FHIR-shaped research JSON may map explicitly reviewed facts to Condition, Observation, Procedure and medication resources with local references and Provenance. Keep unresolved attributes in the review form. Avoid invented patient IDs, birth dates, status, codes and claims of FHIR conformance.
3. **SEARCH** — Build phenotype summaries from reviewed, patient-specific present features. Preserve negation separately. Compare a lexical baseline with MiniLM retrieval over short sections, then group hits by case and display matching passages. Exclude the query, identical content and same-article leakage. Over-fetch passages until there are ten eligible distinct cases or disclose the smaller pool. Generic MiniLM is a baseline with no demonstrated medical accuracy here.
4. **LINK** — Prefer explicit manifest keys or article-scoped figure targets, followed by reviewed panel links. Check namespace uniqueness and cardinality. Resolve assets on demand, retain the supporting anchor and quarantine conflicts. Compare captions with nearby figure references. Treat filenames and proximity as candidate evidence only. A deterministic join is not a learned cross-modal retrieval result.
5. **DESCRIBE** — Start with reviewed visual-type and region labels and original aspect-ratio previews. Distinguish clinical photos, scans, gross or microscopic specimens, graphs, tables, diagrams, composites and unknowns **only if seen**. Caption-derived type or anatomy is a text suggestion. Assess a lightweight classifier later only with labelled examples and an independent test set. Do not use Vision scores for arbitrary figures or claim lesion localisation.

## Evaluation design

- Freeze a small reviewed reference set before tuning. Split by article and group duplicates, related panels and near-identical versions together. Check the same article has not entered both ZIP partitions. Store relevance judgements separately from retrieval features.
- For each eligible query, Recall@K is the number of distinct relevant targets in the top K divided by the total known relevant targets. Macro-average over queries with at least one adjudicated relevant target. Report excluded queries, candidate pool, K, number of eligible queries, and tie policy. Report hit rate separately for multi-relevant queries. With no credible relevance labels, show ranked examples only.
- Similar-case Recall@10 needs independently judged phenotype relevance. Same-article identity or nearest-neighbour scores cannot serve as clinical ground truth. For image-text retrieval define both directions and all valid panels. Withhold filenames, IDs, explicit join tokens and direct caption copies from a learned evaluation. A text-only caption index cannot measure pixel understanding. No Recall@K value is available.
- Check every populated demo field against its exact source sentence. Track missing values, unsupported claims, false positives, assertion errors and wrong-patient links separately. Keep identifiers and sensitive pixels out of screenshots, exports and logs.

## Suggested M3 and 8 GB operating limits

Keep the original 630,258,415 bytes (601.06 MiB) in place. Full extraction would add 624,747,902 bytes (595.81 MiB) of encoded files, bringing the two copies to 1,196.87 MiB before filesystem overhead. Reading individual members avoids this extra copy. Caching all 29,368 images as 256 × 256 RGB arrays alone would consume about 5.38 GiB. Instead, cap an in-memory cache at 64 such thumbnails, roughly 12 MiB of pixel data plus overhead. Use a bounded on-disk cache with eviction if necessary.

These initial engineering budgets require measurement on the target Mac. Start with one reader, one decoded image at a time and no concurrent model inference. Read the central directory with a size and entry cap. Review a small stratified sample before attempting a full stream. Avoid extracting the entire archive. Reject unsafe names, symlinks, encrypted members, excessive expansion and unsupported codecs. Bound decoded pixel dimensions and XML/JSON sizes. Do not follow URLs, execute embedded content or resolve XML entities.

- Start with two images per listed subfolder, 40 in total. Include different sizes, marker types and exceptions. If text arrives, inspect up to 10 narratives per source first. Scale only after confirming fields, linkage, rights and memory use. For a demo, cap the initial reviewed subset at 50–100 cases if available.
- Iterate metadata in batches of 50–100 records. Start embedding with 4–8 passages per batch on CPU. The current encoder uses 16 and Knowledge queues 96 passages per indexing step. Measure peak memory and latency before increasing. Commit progress every 100–250 records. Use a source digest, parser version and ordinal to resume. Publish only complete index versions.
- Reuse installed MiniLM and CPU FAISS. Keep CPU as the default. MPS availability, compatibility and benefit on the target Mac are unverified. Avoid new vision-language weights for the MVP. Close unused models and watch macOS memory pressure and swap.
- One vector uses 384 × 4 = 1,536 bytes. At 100,000 vectors that is about 146.5 MiB per raw copy, or 293 MiB for two copies. At one million it is about 1.43 GiB per copy. SQLite pages, text, identifiers, model memory and temporary copies add overhead. Prefer small exact FAISS shards with merged top-K results if a single index approaches available memory.
- A 16-megapixel RGB decode alone uses about 46 MiB before temporary transforms. Decode one file and cache only bounded thumbnails, for example 256–512 pixels on the long edge. Never hold the entire image collection in RAM.
- Disk budget equals both compressed originals plus measured sample bytes per record scaled to the verified population, vectors, optional thumbnail cache, transaction space and index rebuild headroom. If full extraction is later necessary, add the entire declared uncompressed total and a safety margin. Exact free-space needs remain unknown.

## Time budget after approval

| Hours | Image-only baseline | If matched text and captions arrive early |
| --- | --- | --- |
| 0–2 | Verify rights, hashes, WebP support and representative sample. Confirm filename parsing exceptions. | Verify release identity, case boundaries and one-to-many joins. |
| 2–5 | Stream a bounded manifest, identify duplicate content and preserve source locations. | Index a reviewed subset of linked cases and figures. |
| 5–9 | Build neutral previews, pagination, metadata filtering and review flags. | Build a smaller viewer and join the original supporting captions. |
| 9–14 | Add candidate publication and panel groups with review and correction. | Prioritise READ and a limited FORM with exact evidence. |
| 14–17 | Search identifiers and reviewed tags. Export only approved aggregate summaries. | Add a small case-ranking baseline using the existing local encoder. |
| 17–20 | Inspect duplicate and ambiguous groups. Measure lookup latency and memory. | Review source accuracy, false links and evaluation eligibility. |
| 20–24 | Run existing and new regressions, verify SAFE, test on the M3 and rehearse. | Same quality gate. Omit unsupported metrics. |

If inputs arrive late, keep the viewer and provenance reliable. Defer clinical extraction until verified narratives are available. No advanced model training, diagnostic claim, lesion localisation or benchmark claim belongs in this demonstration.
