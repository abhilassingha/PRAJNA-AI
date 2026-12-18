# Theme 2 ingestion report · 18 December 2026

**The original archives could not be imported in this Linux workspace.** Recursive discovery found the previous audit JSON and helpers. Neither original ZIP nor an authorised case, article, caption or mapping sidecar was available. The connected filesystem does not include the Mac Desktop. No new originals were downloaded or modified.

## Evidence from the supplied inventory

| Input | Reported WebP entries | Reported ZIP check | Independently decoded PMC images |
| --- | ---: | --- | ---: |
| PMC3.zip | 13,176 | PASS | 0 |
| PMC4.zip | 16,192 | PASS | 0 |
| Total | 29,368 | Two reported passes | 0 |

The [earlier audit](THEME2_DATASET_AUDIT.md) reconciles the 29,390 entries with 22 directory records. Its 38 example filenames were used to design candidate parsing rules. A file count cannot establish articles, cases, medical content, unique images, captions, verified relationships or orphan counts. All these collection-level results remain unknown. The earlier audit and plan are historical records of the pre-implementation stage.

[THEME2_MANIFEST.json](THEME2_MANIFEST.json) contains two explicitly separated sections. The original archive entries preserve the reported SHA-256 values and have null image rows. The synthetic section shows actual output from the demo run. The demo uses the expected ZIP basename to exercise the importer. Its hash differs and it is isolated from the local index.

## Executed imports

| Input | Selected | Result |
| --- | ---: | --- |
| Synthetic demo | 4 figures and 4 cases | Four WebPs decoded, four text passages indexed, four explicit links. No repeated payloads. |
| Independent Pillow WebP fixture inside a test archive | 1 | Decoded 128 × 128 pixels. No inferred case, caption, article or modality. Status unresolved. |
| Synthetic directory sample | 40 | First two entries per folder over twenty folders. Twenty distinct payloads and twenty repeats. |
| Synthetic count stress test | 29,368 | All selected WebPs decoded. Manifest had 29,368 rows and 29,348 repeated payloads as constructed. |

The stress test generated two temporary archives with 13,176 and 16,192 entries, repeating twenty solid-colour 64 × 64 lossless WebPs. The SHA-256 of each generated archive was unchanged after both passes. Peak process RSS was 67,360 KiB in this Linux probe, including fixture generation. Import and verification took approximately 6.3 seconds for the full synthetic run. This exercises directory size, manifest writing, iteration and duplicate counting. It excludes neural indexing, realistic pixel sizes, real compression distributions and macOS. Do not use these timings to predict real-corpus performance.

## Producing a private source manifest

Follow the [local import instructions](docs/understand.md). Start with the default folder sample and inspect its `ingestion.json`. Pass a matching authorised companion for READ, SEARCH, FORM and confirmed LINK. The importer writes one `manifest.jsonl` row per selected image under the private active release. The current version excludes standalone files from text processing unless an operator explicitly supplies the companion JSONL. The report distinguishes unsupported files, rejected images, repeated payloads, missing metadata and unresolved links. A complete reference inventory is required to assert orphans.

The original PMC hashes are enforced by default. A hash mismatch aborts before publication. No real PMC fallback is silently replaced by the demo.
