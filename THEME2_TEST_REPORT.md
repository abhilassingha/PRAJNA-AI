# PRAJÑA UNDERSTAND · Test report

18 December 2026 · Linux x86-64 · Python 3.11.18 · pytest 9.2.0 · Chromium via Playwright

**Final run — 332 passed in 230.56s (0:03:50).** The JUnit XML records 0 failures, 0 errors and 0 skipped tests. The 24 browser tests are part of the total. The original 311 tests were retained. Theme 2 adds 20 backend test cases and one browser workflow.

| Test module | Passed |
| --- | ---: |
| Browser | 24 |
| Clinical | 22 |
| Knowledge | 25 |
| Privacy | 61 |
| Refinery | 87 |
| SAFE | 26 |
| Store | 27 |
| Understand | 20 |
| Vision | 40 |

## Regression scope

The complete run used all four original Synthea releases available in this environment. All four acceptance cases and both SAFE browser tests passed. The Synthea archive digests matched their pre-existing baseline after testing. No SAFE engine source was changed in this implementation. The existing tests for Clinical, Knowledge, Vision, Refinery, Privacy and Store ran in the same suite.

The new browser workflow exercises review correction and persistence, form evidence export, phenotype search, clicking a figure link, returning to the case, layout checks at 1366, 820 and 390 pixels wide, and handling an invalid WebP. The browser fixture rejects console errors and external browser requests. A Python audit hook blocked non-loopback socket and DNS requests for the run. Its log recorded no attempts. This instrumentation covers Python and the tested browser session. System-wide traffic was outside its scope.

## Additional checks

- Verified real, non-medical [Pillow 13.0.0 WebP test image](https://raw.githubusercontent.com/python-pillow/Pillow/13.0.0/Tests/images/hopper.webp), SHA-256 `3ad1cd060bff97c8090ca68efe9e25724e830bf5383397ffe7f448d5b825c6ad`. It decoded at 128 × 128 pixels both as an indexed member and through a direct browser upload. This fixture was retrieved separately before offline checks and is excluded from the package.
- The [evaluation](THEME2_EVALUATION.md) reports four synthetic retrieval queries. The [ingestion report](THEME2_INGESTION_REPORT.md) describes a separate synthetic entry-count stress test. These checks do not add to the pytest total.
- The frontend bundle built with esbuild. Ruff passed on the changed Python modules and tests. The environment dependency check with uv passed for 74 installed packages.

## Earlier failures and corrections

An earlier full run completed with 328 passed and one failed. The Refinery handoff browser test exceeded its six-second wait for “Open clinical”. It passed in isolation and in the final full suite without extending the timeout or changing that test. The trigger was not established. Three additional checks for duplicate paths, figure conflicts and treatment qualifiers were included in the final run.

An early form rule suppressed an explicitly documented past procedure. The corrected rule and tests retain an evidenced procedure while filtering unsupported treatment mentions. A separate manual automation check initially searched the entire collection, including the indexed dropdown, when checking the individual WebP preview. Restricting that assertion to the preview panel verified the intended behavior.

No original PMC archive or matching clinical sidecar was available to this runner. No Mac hardware, clinical validity, diagnostic accuracy or FHIR compliance was tested. The source remains uncommitted and unpushed by request.
