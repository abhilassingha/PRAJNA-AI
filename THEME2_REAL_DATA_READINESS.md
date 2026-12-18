# PRAJÑA UNDERSTAND · Real-data readiness

18 December 2026 · Review only · [Gap analysis and required data](THEME2_GAP_ANALYSIS.md) · [Validation checklist](THEME2_VALIDATION_CHECKLIST.md)

**Decision — ready for a supervised local image sample. Real PMC ingestion, verified case links and the 8 GB M3 budget remain open.** The connected Linux workspace contains the inventory and fixtures. The Mac Desktop and original archive bytes were unavailable. The most important finding is that an incorrect panel association can be shown as confirmed when a supplier attests to it. Independently reconcile all proposed links before presenting them as source-verified.

## Source evidence

| Source | Reported ZIP bytes | Reported entries | WebP suffixes | Reported uncompressed bytes |
| --- | ---: | ---: | ---: | ---: |
| PMC3.zip | 306,922,718 | 13,187 | 13,176 | 304,494,118 |
| PMC4.zip | 323,335,697 | 16,203 | 16,192 | 320,253,784 |
| **Total** | **630,258,415** | **29,390** | **29,368** | **624,747,902** |

The [supplied audit](PMC_AUDIT.json) reports two integrity passes and accounts for 22 directory entries. Its JSON digest matched the retained upload. Both reported SHA-256 values match the [importer constants](prajna/understand/corpus.py#L21).

| File | Expected SHA-256 from the inventory |
| --- | --- |
| PMC3.zip | `9eef5ce003b7f695ede9969171ce8a7349005a96ddef43bdc54c304e170aac63` |
| PMC4.zip | `52183f2de7050651d97e7a282441e638c004b5a1cbcd91c78a48c61dc130c7f2` |

The recursive search found same-named test ZIPs. No available input matched the original sizes. No authorised case narratives, caption table or mapping file was found. This review independently decoded **zero original PMC members**. The parser recognised all 38 disclosed filename samples from two of twenty subfolders. Those observations support candidate parsing only. Actual image, case, article, caption, duplicate and orphan totals remain unverified.

**Compatibility check.** Both reported inputs fit the per-archive limits of 1 GiB, 50,000 entries and 2 GiB total declared payload. Still unknown are central directory layout and size (16 MiB maximum), ZIP64 use, codecs, encryption, member paths, CRCs, expansion ratios and pixel dimensions. The importer expects standard single-disk archives with stored or DEFLATE members. Unsupported archive structure can abort the build. An undecodable selected WebP normally gets an invalid row. A successful command or a matching manifest row count alone cannot prove full decoding.

## What actually works

| Area | Current behaviour verified in this review | Evidence boundary |
| --- | --- | --- |
| Local import | CLI discovers ZIPs, checks digests, samples by directory, reads selected members and publishes a versioned SQLite database, private JSONL manifest and aggregate report. A deliberately different hash was rejected in strict mode. | Tested with substitutes using explicit fixture overrides. Only the original pair can prove strict-mode acceptance. The browser opens a prepared index. |
| READ | English rules identify supported mentions and assertions. Reviewers can add, remove and correct source-bound annotations and reload them. | Works on compatible supplied narratives. Synthetic cases exercised this path. WebP files supply no case text to READ. |
| SEARCH | Local MiniLM and FAISS rank case text and return exact source ranges. Results can include negative mentions. | Functional retrieval over imported case text. The earlier four-query demonstration supplies no estimate of clinical relevance. |
| FORM | Rules propose age, sex, diagnosis, treatment and outcome with evidence and a missing marker. A browser download produced a QuestionnaireResponse-shaped JSON draft. | Synthetic evidence only. Reviewed entities and form suggestions can diverge. No conformance or clinical validation. |
| DESCRIBE | A real non-medical 128 × 128 WebP decoded from an indexed test ZIP and direct upload. Both browser paths displayed the same PNG preview. | Dimensions come from decoding. Type, subtype, region and caption come only from supplied linked metadata. No caption generation or medical image classification. |
| LINK | Explicit companion claims can connect a retrieved case to an image and back. The local-index route worked with controlled mappings. | Structural checks cannot establish patient identity or panel correspondence. No image embedding, reverse visual search, diagnostic inference or lesion localisation. |

The **synthetic demo** alone supplies bundled narratives, explicit links and generated illustrations. The five workflows share the same application services with local mode. Opening the original image ZIPs without a companion can enable inventory, path filtering and viewing only. The [gap analysis](THEME2_GAP_ANALYSIS.md) documents the exact input fields and counterexamples.

## WebP lifecycle

1. **Ingestion.** [Vision's view-only decoder](prajna/vision/images.py#L295) checks RIFF length, WebP header, still-image status and dimensions. Archive members are capped at 16 MiB. Individual browser uploads are capped at 5 MiB. Sides must be 32–8,192 pixels with at most 16,000,000 pixels total. A separate check confirmed the regular Vision workflow rejects WebP.
2. **Storage.** The private index records locations, ordinals, digests, dimensions, statuses and associations. It does not embed a WebP image collection. The test database passed SQLite integrity checking. A direct preview does not add a manifest row. Keep original ZIPs available at their original paths.
3. **Display.** [The service](prajna/understand/service.py#L29) reopens the archive and verifies the selected path and digest. A fresh PNG preview retains aspect ratio within 1,024 pixels per side. A test XMP marker was absent from the preview. Burned-in identifiers remain possible.
4. **Export.** The downloaded Clinical JSON contained mentions and text relationships. The FORM download contained case provenance and evidence. Neither included a WebP, PNG preview or caption attachment. The manifest can contain paths and linked captions. Dedicated image and image-bearing clinical exports are unsupported.

## Incremental processing and memory

The [importer](prajna/understand/corpus.py#L154) hashes each archive before and after reading, enumerates directory metadata and counts names in memory. It reads a bounded member into memory and decodes one image at a time. It commits every 100 selected images. Sampling still entails full-file hashing. Local builds publish a new active release after completion. Interrupted builds restart from the beginning.

[Text indexing](prajna/understand/retrieval.py) reads one case at a time, embeds windows of up to 210 tokens in batches of 1–16, and writes vectors to SQLite. Search scans shards of up to 2,048 vectors. Each 384-element float32 vector takes 1,536 bytes before overhead. Sharding bounds the working set, while total search time grows with the number of passages. The CLI batch option controls text embedding.

| Independent Linux probe | Observed result | Peak process RSS |
| --- | --- | ---: |
| Default two-per-folder synthetic sample | 40 rows across 20 folders, 0 rejected | 54.8 MiB |
| Full synthetic entry-count run | 29,368 rows, 0 rejected, all unresolved, 50.07 s including checks | 57.9 MiB |
| Four synthetic 4,000 × 4,000 lossless stills | 4 rows, 0 rejected | 348.3 MiB |
| Four short artificial cases, four figures, batch 4, previews and linked query | Local model indexing and search completed | 542.2 MiB |

The count probe used two generated archives of 297,620,576 and 323,161,024 bytes, matching the reported entry distribution. Each used a repeated 192 × 192 texture with per-member XMP variations. All encoded digests differed despite repeated pixels. This demonstrates why zero byte duplicates cannot establish visual uniqueness. The generated ZIP digests were unchanged after reading. These process peaks came from separate Linux runs. They exclude simultaneous browser, server and system memory. No physical M3 or enforced 8 GB limit was involved. The design supports a small on-device trial. A full-corpus resource guarantee requires the measurements in the checklist.

## Regression and preservation

The existing suite ran in the connected Linux x86-64 Python 3.11.18 environment with pytest 9.2.0, Chromium and all four Synthea inputs. JUnit test identities and counts matched the previous recorded suite exactly.

| Run | Passed | Browser included | Failed | Errors | Skipped | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous final run | 332 | 24 | 0 | 0 | 0 | 230.56 s |
| This review | 332 | 24 | 0 | 0 | 0 | 224.71 s |

Breakdown — 87 Refinery, 61 Privacy, 40 Vision, 27 Store, 26 SAFE, 25 Knowledge, 24 browser, 22 Clinical and 20 UNDERSTAND. The four SAFE archive acceptance tests and both SAFE browser flows passed. The Python network monitor logged zero external attempts. The additional probes above are separate from pytest. The elapsed-time difference does not establish a performance change.

All 133 pre-existing project files checked against their baseline SHA-256 values, including all source and tests. All four Synthea inputs retained their hashes. Only three review documents were added to the project. No commit, push, application change or Theme 3 work occurred.
