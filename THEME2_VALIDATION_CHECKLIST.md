# PRAJÑA UNDERSTAND · Real-data validation checklist

[Readiness decision](THEME2_REAL_DATA_READINESS.md) · [Input contract and gaps](THEME2_GAP_ANALYSIS.md)

Use one copy per release. Blank boxes mean pending. Record pass, fail or blocked with an evidence location for each item. The sample sizes and resource thresholds below are proposed engineering targets for an 8 GB Mac. They have not been met on that device. An image-only result cannot clear the case or link gates.

**Record before testing** — operator, date, permitted use, source release, exact application snapshot including local changes, macOS build, chip, RAM, Python architecture and version, dependency versions, free space, baseline swap, model digest, archive digests and companion digest. Keep member paths, source text, images and draft exports private.

## A · Original source gate

- [ ] Confirm authorised use and a private local directory outside cloud sync. Record exactly one regular file for each required name, with zero symlinks or duplicate names. Verify both independently even though the CLI accepts a single archive.
- [ ] Compare both byte counts and SHA-256 digests with the [readiness table](THEME2_REAL_DATA_READINESS.md#source-evidence). Both must match. Require zero CRC errors in a full local ZIP test. Stop on mismatch. Keep the original files read-only. Do not use the alternate-version flag for acceptance.
- [ ] Verify the two central directories meet the importer limits. Account for 13,187 and 16,203 total entries, 11 directories each and 13,176 plus 16,192 WebP file entries. Review any discrepancy before proceeding.
- [ ] Use the full environment, a separate validation database and the same environment variables for every CLI and app invocation. Confirm WebP support, native arm64 Python 3.11 and the physical Apple M3 with 8 GB RAM. Disconnect external network access after installation.

Example commands from the project directory in the activated environment. Set SOURCE to the directory containing the two originals. Use the exact paths for the hash check if the ZIPs are nested. The CLI searches recursively.

```sh
export SOURCE="$HOME/Desktop/PRAJNA-AI main 2"
export PRAJNA_DB="$PWD/.data/validation-theme2.sqlite3"
shasum -a 256 "$SOURCE/PMC3.zip" "$SOURCE/PMC4.zip"
python -c 'from PIL import features; assert features.check("webp")'
/usr/bin/time -l python -m prajna.understand "$SOURCE" --per-folder 2
```

## B · Image-only run and memory gate

- [ ] **Sample first.** Confirm 20 populated subfolders with at least two members each before expecting 40 rows. Otherwise reconcile the sum of the smaller of two and each directory's count. Require both archive match flags true and zero unexplained omissions. The deterministic first entries are a smoke test. Add a separately chosen review sample spanning both archives, panel types, unusual names, extreme sizes and the largest decoded dimensions.
- [ ] Check the private release under `$PRAJNA_DB.understand/local/`. Read the release name from `CURRENT`. Compare `ingestion.json`, `manifest.jsonl` and `index.sqlite3`. Require one row per selected archive and ordinal, valid member SHA-256 for each, status counts summing to the row count and SQLite integrity result “ok”. Separately record rejected entries, repeated bytes, duplicate paths and parsing failures. Categories can overlap.
- [ ] **Scale after sample review.** Run `/usr/bin/time -l python -m prajna.understand "$SOURCE" --full`. Require 29,368 rows for the audited release. Report successful decodes as total rows minus rejected rows. A claim of 29,368 usable images requires zero rejected entries. Resolve or explicitly exclude every exception. With no companion, require zero linked cases, zero invented captions and null orphan count.
- [ ] Recompute both ZIP hashes after each stage. Require two unchanged digests. On disposable copies only, interrupt a new build and verify the previous active pointer and reviews survive. Remove access to a test copy and confirm preview fails safely. Reopen the original index after restoration.
- [ ] **Measure on device.** Record macOS maximum resident set size in bytes for image import, companion indexing and search separately. Monitor Activity Monitor memory pressure, swap delta and the app plus browser for a 15-minute browsing and search session. Proposed pass requires peak importer RSS under 4 GiB, green memory pressure, swap growth below 512 MiB, no crashes and no failed operations. Record elapsed times and disk growth. Recheck with full text indexing and batches of four. Do not add separately measured process peaks as if measured concurrently.

## C · Companion and link gate

- [ ] Obtain the [required source evidence](THEME2_GAP_ANALYSIS.md#what-to-obtain-from-the-authorised-data-provider). Validate 100% of case boundaries and source mappings against the release crosswalk. Require unique case IDs, resolvable parent articles and no silent truncation. Preserve source offsets and caption provenance. With no companion, mark sections C and D blocked.
- [ ] Start with a reviewed subset. For full validation run `python -m prajna.understand "$SOURCE" --full --batch 4 --cases "/private/path/cases.jsonl"`. Verify companion SHA-256, expected case and passage totals, and `all_cases_read=true`. If capped, stop and report exclusions. Never assert `--complete` without documented coverage across both full archives.
- [ ] Independently compare every proposed link against exact member, official figure, panel, caption, article, narrative anchor and case ID. Require zero wrong-case, wrong-panel or unexplained links. Verify every unsupported and shared association is withheld. Count linked, unresolved, unverified, invalid, duplicate-path, ambiguous and orphan statuses separately. Reconcile every unmatched reference. Record coverage as linked images divided by eligible reference images.
- [ ] Run controlled negative checks in isolation. Include a panel A file with a B caption and reference, a conflicting figure number, wrong article, absent caption, conflicting cases and a truncated companion. Any contradicted pairing shown as confirmed blocks automated linkage approval. **Current gap** — the panel conflict can pass when the provider asserts it. Independent screening is required even for a curated demonstration.
- [ ] Two reviewers inspect at least 100 proposed links or all if fewer, spread across both archives, multiple-case articles and panel types. Separately inspect all conflicting or ambiguous records. Resolve every disagreement. Keep counts and adjudication evidence. A small sample cannot certify the remaining corpus.

## D · Text, review and retrieval gate

- [ ] Select at least 50 authorised cases or all if fewer. Include negation, hypothetical, historical, uncertain and present mentions. Compare extraction to independently reviewed spans, categories and assertions. Require 100% exact source offsets and zero invented spans. Report precision, recall and errors by category and assertion separately.
- [ ] Edit, remove and add annotations, then reload in the same release. Require every saved change to persist and all invalid or overlapping spans to be rejected. Compare FORM after each edit. Manually reconcile every discrepancy before releasing a draft. Do not interpret deleting an entity as deleting a FORM suggestion.
- [ ] Require every populated age, sex, diagnosis, treatment and outcome to match the correct patient, source sentence and range. Verify missing markers, conflicting statements and negatives independently. Require zero unsupported values in approved exports. Check case ID, line, release and companion hash. Keep FHIR compliance unclaimed.
- [ ] Pre-register at least 30 questions with blinded relevance labels, including at least 10 negative, hypothetical or no-answer controls. Keep related article versions and duplicates together. Require 100% exact passage ranges, zero unconfirmed figures in linked results and zero assertions presented as diagnoses. Report query count, eligible corpus size, top-1 matches, recall at a justified rank, no-result rate and negated hits. Agree relevance thresholds before viewing outputs. Without independent labels, withhold accuracy claims.

## E · Display, export and regression gate

- [ ] Run `./start.command` with the validation database. In Clinical Intelligence → PRAJÑA Understand, choose **Open local index**. Verify the release and both source matches. For every sample figure, compare path, ordinal, dimensions, member digest, aspect ratio, orientation and panel to the source. Check at 1366, 820 and 390 pixels. Require no clipping of the figure, external requests, console errors or source text in logs.
- [ ] Confirm unsupported files and animations fail safely. Inspect PNG previews for zero carried EXIF, XMP or ICC metadata. Check burned-in identifying pixels manually. A direct upload must have no stale case or label. Verify all displayed captions and medical labels against supplied records. No image scoring should occur.
- [ ] Inspect both downloaded JSON files for source fidelity and unintended identifiers. Verify neither includes image bytes or a caption attachment. Record dedicated image export as unsupported. If a downstream workflow requires it, leave that requirement open.
- [ ] Run `python -m pytest -v --junitxml=results.xml` with the full development environment, browser, OCR, Vision weights and four authorised Synthea archives. At this snapshot require all 332 expected tests, including 24 browser tests, zero failures, zero errors and zero skips. Compare test identities against the baseline. Verify SAFE archive hashes before and after.
- [ ] Sign off each scope separately — ingestion, Mac resources, text, links, export and regression. Publish aggregate counts, exclusions, unresolved issues and reviewer sign-off only. No engineering gate constitutes clinical validation.
