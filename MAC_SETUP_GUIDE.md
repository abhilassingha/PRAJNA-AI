# Run PRAJÑA SAFE on a Mac

SAFE opens inside **PRAJÑA AI → Privacy Engine → PRAJÑA SAFE**. This is the existing app and uses its local SQLite workspace. Keep the source, data and downloads in a private folder outside cloud sync. Only use authorised synthetic samples.

## One-command validation on your M3

The intended machine is the reported Apple M3 with 8 GB RAM and macOS 27.2.1. A dry run using macOS 27.2 arm64 wheel tags resolved the full Python 3.11 package set. This is a package check only. See [the validation report](MAC_VALIDATION_REPORT.md) for separate Linux results.

Use a **freshly extracted copy**. Install native CPython 3.11 if needed, then open Terminal in the folder containing `app.py`. For all tests including English OCR, make sure `tesseract --list-langs` includes `eng` before starting. If Homebrew is already installed, `brew install tesseract` provides Tesseract. Keep all four original ZIPs together in Downloads or the folder described in step 3. Close memory-heavy applications. Leave internet access on for installation.

```sh
chmod u+x start.command validate-mac.command
./validate-mac.command
```

For a different dataset folder, first run `export PRAJNA_SAFE_DIR="/path/to/your/ZIPs"`. For a different Python location, set `PRAJNA_PYTHON` to the absolute path to a native Python 3.11 executable. Only the four expected filenames are read. An archive with a different checksum stops validation.

The command checks the host and source hashes, creates a fresh virtual environment, installs full runtime and test dependencies, sets up Chromium, installs the Vision weights if absent and verifies both models. It runs the launcher and four browser workflows, stops the temporary server, then runs the complete regression suite. The tests use temporary databases. It prints the path to **a new MAC_VALIDATION_REPORT.md** under `.data/validation-…`. In Finder, press Command+Shift+G and paste the reported path to open it. A failed or skipped test prevents a complete pass. A missing or unsuitable Python can stop the shell before the report is created.

Use `./start.command` after successful validation to start the normal app. If a previous `.venv` already existed, it was preserved. In that case use the interpreter path recorded in the new report, for example `PRAJNA_PYTHON=".data/validation-…/venv/bin/python" ./start.command`, replacing the example path with the recorded one. The validation command installs a new environment on every run. For routine use just start the app. The manual steps below are an alternative installation procedure.

## 1. Check this Mac

Open Terminal in the extracted project folder containing `app.py`. Record the results locally. If the project already has a working Python 3.11 environment, preserve it. Do not copy a virtual environment from another machine.

```sh
sw_vers
uname -m
sysctl -n hw.memsize
python3.11 -c 'import platform,sys; print(platform.machine(), sys.version)'
```

Use native 64-bit CPython 3.11 from python.org or your existing installation. Apple Silicon should report arm64 for both architecture checks. If Python reports x86_64 under Rosetta, use a native Terminal and interpreter. Intel should report x86_64. The launcher prints the platform, Python version, memory and core package versions. Node and npm are only needed for editing the interface.

**Validation status** — No physical Mac was connected. Binary-only dependency resolution for the SAFE environment succeeded in simulations targeting macOS 14 and 15 on both architectures. This checks package availability only. Actual installation, startup and browser behaviour need verification on your Mac.

## 2. Install once while online

For the Theme 1 demonstration, use the following in a fresh copy of the project.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --only-binary=:all: -r requirements-safe.txt
python -m pip check
chmod +x start.command
```

This installs the dependencies for SAFE and the existing app shell. It omits optional PDF ingestion, DICOM and machine learning dependencies needed by other engines. No models are needed for SAFE. Keep any existing full installation and update it using `python -m pip install -r requirements.txt` in its own environment.

For **all engines** on native Apple Silicon, the full requirements resolved in a macOS 15 binary-only dry run. Use `requirements.txt` in place of `requirements-safe.txt` in a fresh environment, then follow [model installation](README.md#start-the-app). Full pins include FAISS requiring macOS 15 wheels and PyMuPDF with no matching Intel wheel in our checks. Full Intel Mac support is unverified. Use the SAFE installation for the demo if full dependencies cannot be installed. Do not silently downgrade scientific dependencies.

## 3. Place the four ZIPs

Run `mkdir -p .data/synthea`, then `open .data/synthea`. Copy the four **unchanged** archives into this folder with these exact names. Leave them compressed. They are intentionally excluded from the source distribution.

```text
synthea_sample_data_csv_latest.zip
synthea_sample_data_fhir_stu3_latest.zip
synthea_sample_data_fhir_dstu2_latest.zip
synthea_sample_data_ccda_latest.zip
```

Alternatively set `export PRAJNA_SAFE_DIR="$HOME/Downloads"` in the launch Terminal if the originals are there. The app reads only the four known filenames in that directory. To avoid a local copy, you can also choose one ZIP manually from the Dataset page. Compare `shasum -a 256 .data/synthea/*.zip` with [the validation report](HACKATHON_VALIDATION_REPORT.md). A different snapshot can produce different results.

[.env.example](.env.example) lists optional settings. To customise them, copy it to a private `.env`, edit the paths and run `source ./.env` from the project root before launch. Only source files you trust. The launcher does not execute settings files automatically.

## 4. Start every session

```sh
./start.command
```

Open http://127.0.0.1:8501 in a local browser. Keep Terminal open while working. Stop with Control+C. After installation the SAFE workflow works locally without Codex, an API account or a model download. To use a different interpreter set `PRAJNA_PYTHON` to its executable path. To avoid a port conflict use `./start.command --server.port=8502` and open the port shown in Terminal.

## 5. Verify before presenting

1. Disconnect from the network after installation. Open Privacy Engine and choose PRAJÑA SAFE. Select CSV and **Open local CSV**. Expect 18 tables, 299,758 data rows and 112 patients for the supplied snapshot.
2. Inspect Profiling and Privacy risk. Review the grouping fields, target k and suppression under Anonymisation. Preview, check warnings, then execute. Verify that the row count and class histogram agree.
3. Open Export centre, acknowledge risks and download the patient CSV and PDF. Download metadata last. Inspect CSV as text to preserve leading zeroes. Open PDF and JSON. Compare file hashes with metadata.
4. Clear the session and repeat separately for STU3, DSTU2 and C-CDA. Enable **Add stable record tokens** before the FHIR previews to exercise both JSON collection exports. Recheck original ZIP hashes.
5. To run the SAFE acceptance tests from the activated environment, install test tools while online, then run these commands. Four archive tests and one large upload test depend on those ZIPs. Treat skips as incomplete verification. The final command requires all four files. It starts the actual launcher with a temporary database, runs Chromium at three widths, reads each export, checks file hashes and internal FHIR links, and stops the test server.

```sh
python -m pip install pytest==9.2.0 pypdf==7.4.0 playwright==1.66.0
python -m playwright install chromium
python -m pytest tests/test_safe.py tests/test_browser.py::test_safe_upload_review_and_exports tests/test_browser.py::test_safe_large_fhir_upload -ra
python -m scripts.verify_safe
```

For full regressions install `requirements-dev.txt` in the full environment, install Chromium and the Vision checkpoint, then run `python -m pytest -ra`. Test the existing engines using the [README walkthroughs](README.md). Record the model, operating system, versions, counts and errors without including source data.

## Troubleshooting

- **Permission denied** — review the local script and run `chmod +x start.command` or `sh start.command`. Do not disable system security protections.
- **No compatible distribution** — verify CPython 3.11, OS version, native architecture and current pip. Use the minimal SAFE requirements for the hackathon if the full stack is unavailable.
- **Missing Open local button** — check filename, directory and read permission, then refresh. Choose the ZIP manually if needed.
- **No usable patients** — verify the selected source version and the original ZIP checksum. Avoid re-zipping in Finder, which can add unsupported metadata files.
- **Storage error or invalid key** — check free space and permissions on the database directory. Keep an existing key private and intact. Changing the key changes tokens. A separate database directory isolates demo keys and history.
- **All rows suppressed** — inspect the selected fields and try coarser age or location groups. A lower threshold changes the disclosure risk. Document that choice.
