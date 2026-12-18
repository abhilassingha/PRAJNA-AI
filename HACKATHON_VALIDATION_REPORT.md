# PRAJÑA SAFE · Theme 1 validation

**Native Mac verification is outstanding.** The recorded runs were on Linux x86-64. The integration is in the existing PRAJÑA AI working tree on main, based on `7c8f3f61531072df67d7675c1c0122ef724eac01`. This is the baseline only. No new commit or push was made.

## Final Linux results

**311 passed, 0 failed, 0 skipped** in 220.32 seconds. All **23 Chromium tests** passed. Test counts below are disjoint. The separate four-archive launcher demonstration is outside these totals. The network audit recorded no non-loopback events during the final pytest invocation.

| Test file | Passed |
| --- | ---: |
| Browser integration, including two SAFE workflows | 23 |
| Clinical | 22 |
| Knowledge | 25 |
| Privacy | 61 |
| Refinery | 87 |
| SAFE, including all four supplied archives | 26 |
| SQLite store and validation | 27 |
| Vision | 40 |
| **Total** | **311** |

## Recorded environment and method

The checkout was clean before work. Inspection covered the Streamlit host, Preact and esbuild interface, SQLite schema and transactions, existing Privacy implementation and regression tests. SAFE uses the shared classification helpers, transformations, metrics, reporting, export and browser component. There is one additive run-history table and index.

- Linux x86-64, 33.3 GiB total memory, CPython 3.11.18, Streamlit 1.68.0, pytest 9.2.0, Playwright 1.66.0 and system Chromium 156.0.8078.79. Node 24.22.3 and npm 11.19.1 rebuilt the bundled interface.
- All full runtime and development pins matched the Linux environment, including CPU builds for PyTorch and Torchvision. A separate minimal SAFE virtual environment was installed and used to serve the four-archive browser demonstration. Both environments passed dependency consistency checks.
- The final regression invocation used `python -m pytest -v -ra --tb=short` with `PRAJNA_SAFE_DIR` pointing to the four originals through local file links. A Python audit hook rejected non-loopback socket connections, hostname lookups and datagram sends. Browser tests monitored errors and off-host requests. These checks do not establish machine-wide network isolation.
- The separate `python -m scripts.verify_safe` demonstration started `./start.command` on a temporary loopback port. The browser exercised all six pages for each supplied archive. STU3 used browser upload. CSV, DSTU2 and C-CDA used the configured local folder. Each export was read and checked against the receipt. All four workflows passed. No console errors, page errors, off-host HTTP requests, external WebSockets or main-page horizontal overflow were detected by this check.
- An early full-size STU3 upload hit Streamlit's 25 MB inbound widget limit after base64 encoding. The fix allows a 35 MB envelope with the same 24 MiB ZIP cap. The browser suite now includes this exact upload and a linked FHIR download. An early manual automation run also encountered two matching main elements, and a development bundle rebuild reset an in-flight session. The final scripted check ran without rebuilding during the session.

## Supplied files and observed results

| Source | ZIP content | Accepted records | Patient rows | Browser width | Generated downloads |
| --- | --- | ---: | ---: | ---: | --- |
| CSV | 18 tables | 299,758 rows | 112 | 1440 | CSV, PDF, metadata |
| STU3 | 112 transaction Bundles | 135,137 resources | 112 | 820 | CSV, FHIR, PDF, metadata |
| DSTU2 | 112 transaction Bundles | 127,589 resources | 112 | 390 | CSV, FHIR, PDF, metadata |
| C-CDA | 112 XML documents | 112 documents | 112 | 1440 | CSV, PDF, metadata |

The CSV adapter verified 299,076 patient foreign keys. It counted 46 exact duplicate rows across tables and kept them in source totals. The STU3 and DSTU2 adapters resolved 351,823 and 253,676 in-bundle references respectively. They counted 50,936 and 42,027 external or unresolved references, excluded from the release. C-CDA yielded 1,211 sections with 48,465 entries. No patient matching between formats was attempted.

Each separate demonstration used the proposed plan with group suppression at k = 3 and stable tokens enabled for FHIR only. Each retained 83 of 112 rows (74.1%) and suppressed 29. Minimum k moved from 1 to 3. After processing, the first coded condition still had minimum distinct l = 1 and maximum categorical t = 0.8313. Binned encounters had l = 2 and t = 0.7108. **There is residual attribute disclosure risk.** Results refer only to the projected table. Age bands use the UTC run date and may change on replay.

All four PDFs opened with three pages. Each FHIR collection contained 83 Patient and 83 linked Condition entries. Checks verified internal references using the version-specific target field. The outputs have not been through an independent HL7 conformance validator.

### Original ZIP SHA-256

The source files were read in place and their checksums matched before and after processing.

| Filename | SHA-256 |
| --- | --- |
| synthea_sample_data_csv_latest.zip | `2d96d9ea4dc099f433e648d6403a8651b5c5362c8d706ac8aeffb98ed33b5426` |
| synthea_sample_data_fhir_stu3_latest.zip | `48f2783c51154088effe6166a1b0a1c82ffe44d77e7f7c1da409b2d0e2e7198d` |
| synthea_sample_data_fhir_dstu2_latest.zip | `ee2b7a324f6bb8048fff4380f4e8323647ebde2527e6e01fede2bb27c8a1a751` |
| synthea_sample_data_ccda_latest.zip | `5c6be04915ab82d8970525da23764f981a412984a8cef8ba85ebc6ba085d15dd` |

## Scope and remaining issues

| Status | Evidence and boundaries |
| --- | --- |
| Fully implemented and tested on Linux for these inputs | Four archive adapters, inventory, single-patient projection, field roles and locked identity removal, k, distinct l, categorical t, masking, suppression, grouping, stable tokens, before/after utility, preview, confirmation, aggregate receipt, replay and supported downloads. |
| Implemented but partially tested | Structural detection of format variants, malformed inputs, memory bounds and classification heuristics. Tests include duplicates, incorrect versions, unsafe XML and traversal paths. The full range of possible hostile archives, low-memory machines and alternate Synthea versions has not been tested. |
| Not implemented | Generic FHIR or C-CDA sanitisation, a full longitudinal export, external reference resolution, cross-format patient linking, FHIR Latest, formal HL7 validation, free-text redaction, automated legal clearance and a standalone SAFE history browser. Cancelled drafts have no durable receipt. |
| Not validated on Mac | No access to the target computer's OS, hardware, installed tools or browser. No physical Apple Silicon, M3, Intel Mac, Safari or Mac offline test. Binary-only dependency dry runs resolved SAFE for macOS 14 and 15 on arm64 and x86_64. Full development dependencies resolved for simulated macOS 15 arm64. Full macOS 14 arm64 resolution lacked a matching FAISS wheel. Intel full resolution lacked a compatible PyMuPDF wheel. |

Use [Mac setup and verification](MAC_SETUP_GUIDE.md) on the target computer. Keep the four original ZIPs separate from the source distribution. See [ingestion](docs/safe.md) and [privacy limitations](PRIVACY_LIMITATIONS.md) before presenting the demonstration.
