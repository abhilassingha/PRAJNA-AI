# PRAJÑA Refinery · Milestone 5

Refinery works inside the single-user Streamlit workspace. Use synthetic data only. A table can be structurally correct and still contain patient identifiers, biased labels, measurement errors or information from the future. No output certifies anonymity, clinical validity, regulatory compliance or model performance.

![Column inspection on a synthetic cohort](refinery.png)

## Guided example

1. In **Data Refinery**, download **Demo CSV** or use [the included table](../samples/refinery-demo.csv). Choose **Import data**, select or create a project, import the file and choose **Open refinery**. This synthetic fixture has 12 rows, seven columns, one blank measurement and one duplicate row.
2. Inspect **weight_kg** in **Profile**. The median of the 11 observed entries is 65. The repeated subject is a reason to check grouping. The literal site value `unknown` remains a category.
3. In **Clean**, preview removing duplicate rows. Check the excluded row and the new row count of 11. Cancel to keep the current view, or choose **Confirm and apply**. Reopen the dataset to replay confirmed steps.
4. In **Harmonise**, select **site**. Enter `SOUTH => South` on one line, supply a source such as “Demo codebook” and a version. Unlisted terms remain unchanged. Inspect the preview before applying. For a unit conversion, confirm consistent source units and provide a new heading that states the destination unit.
5. In **Outliers**, inspect **weight_kg** with the IQR rule. Review the histogram, bounds and row references. Keep the observation for this demonstration. A statistical outlier can be a valid clinical measurement.
6. In **Features**, select **Ratio**, choose weight then height and name the feature `mass_per_cm`. Review units and missing values. This is a demonstration of arithmetic only.
7. Use **Readiness** to assess **outcome** with **subject_id** as the subject field. In **ML preparation** use a group split, select **weight_kg** as numeric and **site** as categorical. Inspect the fitted settings, counts, shared feature patterns and unseen categories. Confirm the split to enable train, test and configuration downloads.
8. Use **Export** to select cleaned columns, review disclosure risks and download files. **Reports → Research readiness** reopens the latest saved view. Use **History** to inspect each configuration and preview undoing the last active step. A new data transformation clears the previous assessment and split. Saving a new assessment supersedes a prepared split. Undo can restore a previous configuration.

## Architecture and migration

- `app.py` routes `refOpen`, `refPreview`, `refApply`, `refOutliers`, `refReference`, `refTransfer` and `refExport` commands to `prajna/refinery/service.py`. The existing component supplies loading states, fixed validation errors and chunked downloads. `ui/refinery.jsx` and `ui/refinery.css` use the shared Preact shell, fonts and colour variables. The built bundle is checked in.
- `Store` adds two tables with `CREATE TABLE IF NOT EXISTS`. No existing column is changed. `refinery_steps` stores dataset, revision, UTC creation time and a JSON event. `refinery_sources` stores the originating engine, status and source timestamp for explicit snapshots. Both reference the dataset with cascading deletion. Back up the SQLite file before upgrades.
- Each open revalidates the stored source hash and structure. The service rebuilds working columns from immutable bytes and the active steps. Preview returns examples and counts. The server retains one pending configuration per browser session, bound to the file and revision by a single-use random ticket. Only explicit confirmation can append an event. Write transactions recheck the revision and roll back if replay or reporting fails. Undo appends an event and retains the original history. Reopening or changing the source in the interface discards the visible preview.
- History stores user rules and feature lineage, including source fields, outputs, operation, parameters, manual confirmation, timestamp and optional reference. It does not store preview examples or full working tables. A reviewed flag records the user's confirmation, not independent review. The current engine and dependency versions affect replay. Keep a copy of the source, the software version, exported history, settings and report for reproducibility.
- Input limits follow Data Import. Each CSV or flat JSON file must be UTF-8, at most 5 MiB with 1–50,000 records and 1–256 fields. Refinery reuses Privacy's table reader and adds case-insensitive uniqueness after normalisation. Headings are limited to 120 characters. Working tables have at most 1.5 million cells. Operations are limited to 16 KiB of parameters, 40 active steps and a 2 MB history budget with undo still available. A changed table cannot exceed 16 million value characters. Exports are generated in memory. Cleaned and split tables have a 48 MiB output limit. Smaller jobs are preferable on modest hosts.

## Data interpretation

`profile.py` reads CSV and JSON values as text or null using the shared reader. JSON numbers may change lexical representation. Preserve leading zeros with strings. Null, absent keys, empty strings and whitespace-only values are missing. Literal NA, N/A, unknown, not recorded, null, none and missing strings remain observed. Row references are one-based in the current step input, excluding headers and empty CSV lines. Duplicate counts are repeats after the first equal tuple. Equal column vectors, including null positions, are flagged.

Types are inferred from current observations. The type shown may differ from the stored representation of a numeric-looking string. Summary statistics describe observed numeric values with population standard deviation and linearly interpolated quartiles. Arithmetic uses floating point and rejects non-finite values or magnitudes exceeding 1e100. Avoid converting precision-sensitive identifiers. Diagnostics flag mixed numeric and text values, case and spacing variants, candidate date strings that fail parsing, and slash dates with more than one valid interpretation. A column with one observed level is constant. A nonconstant column with a level at or above 95% is near constant. At least 20 levels and 80% distinct observed values triggers a high-cardinality warning.

Column inspection displays the top 20 frequencies and target inspection the top 50, with long labels shortened. Previews show up to five changed rows and eight fields per side, with long cells shortened. Counts and operations use the complete working data. Privacy suggestions can misclassify codes, phone-like numbers and unstructured text. Suspected direct identifiers, record tokens and detected copies are withheld from data exports and feature selection. Renaming a flagged field does not clear the flag. Review the remaining fields and use Privacy before sharing. Refinery cannot detect hidden identifiers reliably.

## Cleaning, harmonisation and features

- `cleaning.py` supports deduplication, dropping fields or missing rows, renaming, validated conversions, whitespace and case changes, filters, explicit removal of invalid dates or numbers, fixed arithmetic and imputation. Mode ties require an explicit choice. Numeric constants require observed numeric data or an empty field. Boolean conversion accepts true and false. An invalid conversion aborts the step. A filter keeps matching rows and excludes missing values. Equality and substring filters compare text. Ordered comparisons require numbers. Operations cannot remove every field or row.
- `harmonise.py` applies exact user mappings of up to 200 source terms. Enter one `source => destination` pair per line. The editor trims spaces around each pair. Unlisted and multiply mapped values retain the original value and are counted for review. The preview shows up to 30 unresolved groups. No sex, gender or clinical terminology equivalence is inferred. The dictionary retains source, version, pairs and any supplied citation. Built-in reversible units cover kg/g, mg/g, cm/m, L/mL and Celsius/Fahrenheit. Multipliers and offsets are recorded. There is no inference of analyte, source unit or mixed units.
- Date operations accept year-month-day, day/month/year, month/day/year, ISO timestamps or 24-hour time with seconds. Normalisation preserves an existing offset. No time zone is inferred. Specify the format yourself for ambiguous dates.
- `features.py` creates sums, products, differences, ratios, log, standardised values, year, month, day, grouped categories, binary indicators, one-hot and ordinal fields. Missing inputs propagate. A zero denominator or nonpositive log input rejects the step. Define categorical levels explicitly in order, one per line, up to 64. Ordinals start at zero. One-hot suffixes start at one in the same order. These rules do not evaluate expressions or run user code.
- `statistics.py` uses fences of Q1 and Q3 extended by threshold times IQR, absolute population z-scores or absolute modified z-scores based on 0.67448975 times deviation from the median divided by MAD. Bounds are inclusive. Missing values are ignored. Zero standard deviation or MAD prevents that score. Inspect the first 20 flagged observations and distribution before electing to exclude all flagged rows. There is no automatic removal or winsorisation.

## Research and ML limits

Readiness checks report repeated identifiers, duplicate observations, missing or constant targets, class ratios at least 4 to 1, rare levels, small tables under 30 rows, cardinality, suspicious headings and exact copies or common lineage with a chosen target. Absolute Pearson correlations at least 0.90 use pairwise-complete numeric values and at least three observations. On wide tables the scan considers at most 48 varying numeric fields in order, prioritising a numeric target, and decreases this count for large tables to bound computation. These are heuristics. Inspect time ordering, provenance, treatment information, sampling design and indirect proxies independently. Continuous targets can produce unhelpful class warnings.

`ml.py` requires a target, explicitly selected fields and their numeric or categorical treatment. It rejects target and grouping fields, detected identifiers, exact copies and shared target or group ancestry in the feature list. The seed controls a local pseudo-random generator. Random and stratified splits round the requested test fraction with at least one row on each side. Stratification requires capacity for every observed class in both partitions. Group splits shuffle whole subjects, may differ from the requested percentage and do not simultaneously stratify. Missing targets and missing selected groups are rejected. Grouping relies on stable source identifiers. Review shared identifier fields, identical transformed feature patterns, class coverage and small partitions before use.

The split precedes fitting. Mean or median imputation and optional population standardisation use training observations only, with scaling calculated after imputation. Constant training features use a scale of one. Categorical fields use the training mode with a lexical tie break and training-only one-hot levels. Unknown test categories produce zeros and are counted. Entirely missing training features and training vocabularies exceeding 64 levels or 160 characters per level are rejected. Exploratory whole-table mean, median, mode, scaling and statistical exclusions block splitting until undone. Manually defined rules can still leak information if selected after inspecting holdout observations. Use prespecified rules and a separate final validation cohort.

The exported preprocessing JSON contains the settings and fitted models. To reuse it from Python with compatible working columns in `data`:

```python
import json
from pathlib import Path
from prajna.refinery.ml import transform

config = json.loads(Path("prajna-refinery-preprocessing.json").read_text())["preprocessing"]
indices = range(len(next(iter(data.values()))))
features, unseen = transform(data, indices, config["models"])
```

Use only trusted configurations and matching inputs. The configuration covers the final training preprocessing. Apply the same preceding transformation rules separately. No model training, clinical validation or performance estimate is included.

## Transfers and exports

- Privacy and Clinical transfers are available from the source panel. Privacy regenerates the saved JSON using its existing validated plan, including residual risk and pseudonymisation warnings. Clinical requires a saved project TXT review and copies mention, category and assertion only. Phrases can contain identifiers. Rows describe mentions from a single note.
- Select a Knowledge document and physical page when mapping terms. **Inspect passage** shows the beginning of the first indexed passage on that page. A citation records title, digest and page. A passage cannot validate a proposed mapping. Deleting a library item does not erase prior citation metadata.
- Vision offers a transfer in its export panel after scoring. Select the destination project explicitly. Only the current server-side scores, model name, release, timestamp, synthetic flag and research warning are included. The single row cannot support a train/test split. Scores are uncalibrated research values.
- `bridge.py` stores each confirmed, validated flat JSON snapshot as a new project dataset. Privacy and Clinical use the source project. A snapshot survives source deletion and must be deleted separately. No automatic joins, image pixels, raw notes, Privacy secrets or reference vectors are transferred.
- `exports.py` creates selected-column CSV or JSON, training and test CSV, plus JSON profile, history, dictionary, feature metadata, fitted configuration and unified readiness report. Use the report alongside table files for source and pipeline SHA-256, revision and provenance. CSV quotes fields and prefixes risky text with an apostrophe. JSON preserves nulls and explicitly converted types. Exported reports and parameters can disclose sensitive terms, rare values, counts and headings. The user must review all artifacts. Files, database contents and browser session data are unencrypted. The app is single-user and has no regulatory certification.

## Verification

Use the [project setup and test instructions](../README.md#development-and-checks). There are no new runtime packages or model downloads. See [dependency notices](dependencies.md).

```sh
npm run build --prefix ui
.venv/bin/python -m pytest -q tests/test_refinery.py
.venv/bin/python -m pytest -q tests/test_browser.py -k refinery
.venv/bin/python -m pytest -q
```

### Recorded Linux quality gate

On Linux x86-64 with Python 3.11.18, pytest 9.2.0 and CPU PyTorch, the unchanged Milestone 4 baseline at `754b203d4d5e9eb032bf7c21f85f36accfefdcc7` passed 193 tests in 111.47 seconds with no failures or skips. The Milestone 5 run passed **283 tests in 138.87 seconds, 0 failed and 0 skipped**. All 193 original test IDs were present.

| Suite | Passed |
| --- | ---: |
| Refinery backend | 87 |
| Privacy | 61 |
| Clinical | 22 |
| Knowledge | 25 |
| Vision | 40 |
| Storage and validation | 27 |
| Chromium integration across workspaces | 21 |

The three new browser cases exercised CSV preparation and reports, JSON error handling and a saved Clinical review transfer. The CSV flow checked layouts at 1440, 820 and 390 pixels. The suite found no browser console errors, off-host HTTP or WebSocket requests or synthetic private markers in captured server and console logs. A Python audit hook blocked nonlocal socket operations and DNS requests during the runs and recorded no external attempts. This is scoped to the exercised workflows and default logging. No native OS-wide traffic audit was performed.

An additional migration check used a populated database created before implementation using the Milestone 4 Store. The six existing tables retained all their rows after migration, confirmation and replay. SQLite integrity and foreign-key checks passed. The tests also checked transaction rollback, stale revisions, original source bytes, pipeline replay, repeated exports and isolation of training statistics when holdout values changed. The six original sample files retained their hashes. Two consecutive production UI builds produced identical bundle hashes.

Apple M3 hardware, Safari, physical mobile devices, multi-user safety and clinical validity were not tested.
