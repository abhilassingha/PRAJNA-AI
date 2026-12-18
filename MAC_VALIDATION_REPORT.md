# PRAJÑA SAFE · Mac validation report

**Native Mac validation is pending.** The only available execution host was a Linux x86-64 cloud computer. No application process ran on the user's Mac during this session. No files, environments, models or settings were changed on that Mac.

## Target Mac

| Check | Actual status |
| --- | --- |
| Hardware and OS | User reported Apple M3, 8 GB RAM, macOS 27.2.1. These values have not been independently read from the device. |
| Python | The project requires native arm64 CPython 3.11. The installed Mac interpreter and Rosetta status are unknown. |
| Python package compatibility | An offline binary-only resolver dry run with CPython 3.11, arm64 and macOS 27.2 platform tags resolved 73 full development and runtime packages, including all 18 direct pins. The smaller SAFE set resolved 36 packages. The patch version is outside the platform tag. |
| Remaining local checks | Install wheels and load native libraries, verify MiniLM and Vision, start Streamlit, run Chromium and OCR, test all engines, check file permissions and observe memory pressure on the 8 GB device. Safari was not tested. |

Resolution used cached package metadata and verifies candidate availability only. It cannot establish runtime compatibility on the reported OS. For comparison, full resolution succeeded for macOS 15 arm64. On macOS 14 arm64 the pinned FAISS package lacked a wheel. Intel targets also lacked matching PyMuPDF, Torch and Torchvision wheels. No dependency pins were weakened.

## Executed on Linux

- Compared the working tree to all 111 entries in the original SAFE source ZIP before editing. Every file matched, including the launcher, bundled interface, tests and setup guide. ZIP CRC checks passed. The source ZIP SHA-256 was `4954c4bbda85a11a03b5be629f2f2aa79b1e89cb3e97bfca3cbb30c203b186cd`.
- Verified owner execute permission on `start.command` in the filesystem and source ZIP. Shell syntax passed. It changes to the project directory, defaults to the local virtual environment, checks Python 3.11 and the versions of core packages, uses a private umask and binds Streamlit to loopback. No hardcoded Linux runtime paths were found in the inspected Python, JSX or shell sources. No missing application files or permission failures were observed in these local runs.
- Created a fresh isolated Python 3.11.18 environment and installed the full requirements and test tools using cached packages with matched transitive pins and CPU Torch builds. All 18 direct pins matched. Dependency checks passed for 74 installed packages. Both the MiniLM weights and configuration and the installed Vision checkpoint passed checksum checks.
- Launched the full app through `start.command` using a temporary SQLite database. The separate verification script ran Chromium through all six SAFE pages for each of the four original datasets, checked the files and stopped its server. The browser checks recorded no console or page errors, external HTTP requests, external WebSockets or main-page horizontal overflow. The Python network monitor recorded no non-loopback events during these runs.
- No GitHub push was made. The original archives were opened read-only. All four ZIP SHA-256 digests matched the [original inventory](HACKATHON_VALIDATION_REPORT.md) before and after processing.

## Linux regression results

**311 passed, 0 failed, 0 errors, 0 skipped. 23 browser tests passed.** The full run took 220.89 seconds. The 23 Chromium cases are included in the total. The other tests comprised 61 Privacy, 26 SAFE, 22 Clinical, 25 Knowledge, 40 Vision, 87 Refinery and 27 store and validation cases. The separate four-archive walkthrough is excluded from the pytest count.

## Browser and export results on Linux

| Input | Content processed | Retained patient rows | PDF pages | FHIR collection | Viewport width |
| --- | ---: | ---: | ---: | --- | ---: |
| CSV | 18 tables, 299,758 rows | 83 of 112 | 3 | Inapplicable | 1440 px |
| STU3 | 112 Bundles, 135,137 resources | 83 of 112 | 3 | 166 entries | 820 px |
| DSTU2 | 112 Bundles, 127,589 resources | 83 of 112 | 3 | 166 entries | 390 px |
| C-CDA | 112 XML documents | 83 of 112 | 3 | Inapplicable | 1440 px |

The large STU3 archive went through browser upload. The other three used the configured local archive folder. CSV row counts, PDF readability, metadata and release checksums were verified. FHIR references were checked against included patients using the correct version-specific link. No external conformance validator was run.

All four patient projections went from minimum k of 1 to 3. First-condition minimum distinct l remained 1 and maximum categorical t was 0.8313. These results leave residual disclosure risk. The FHIR subsets are pseudonymised and linkable. The checks do not certify anonymisation or clinical use. See [privacy limitations](PRIVACY_LIMITATIONS.md).

## Native handoff

Use a freshly extracted copy of the prepared source. Place the four original ZIPs together in Downloads or set `PRAJNA_SAFE_DIR`. With a native CPython 3.11 and English Tesseract available, use Terminal in the folder containing `app.py`.

```sh
chmod u+x start.command validate-mac.command
./validate-mac.command
```

This installs into an isolated environment, checks the host and model files, runs the browser and regression stages sequentially, and prints the path to a separate local `MAC_VALIDATION_REPORT.md`. All four source hashes must match. Missing or skipped tests prevent a complete pass. This command requires internet access for initial installation. See [Mac setup](MAC_SETUP_GUIDE.md). The macOS guard was tested on Linux and refused to generate a native pass.
