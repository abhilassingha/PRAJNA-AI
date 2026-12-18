# PRAJÑA AI · प्रज्ञा

A local medical data research workspace. Milestone 5 adds PRAJÑA Refinery for profiling, reviewing and preparing research tables alongside Privacy, Clinical, Knowledge and Vision.

**Use synthetic clinical data and authorised non-confidential references only.** This single-user prototype has no sign-in, encryption at rest or clinical validation. Anyone with access to the running app can manage all projects. It makes no compliance or diagnostic claims.

![Milestone 1 dashboard in dark mode](docs/dashboard.png)

[View the Milestone 1 light theme at tablet width](docs/tablet.png)

## Theme 1 · PRAJÑA SAFE

Follow the [Mac setup guide](MAC_SETUP_GUIDE.md) for Python 3.11, the local launcher and dataset placement. After setup, run `./start.command` and open **Privacy Engine → PRAJÑA SAFE**. Upload one original Synthea ZIP or open it from `.data/synthea` or `PRAJNA_SAFE_DIR`. The existing project import workflow remains available separately.

1. Select CSV, FHIR STU3, FHIR DSTU2 or C-CDA. Inspect the archive inventory and any exclusions.
2. Review the patient projection under Profiling. Check the source groups under Privacy risk.
3. Choose roles and transformations under Anonymisation. Direct identity fields are locked for removal. For FHIR collection export enable stable tokens.
4. Preview and execute, then compare the class sizes, sensitive attributes, suppression and information loss. Review residual risk and export the patient CSV, optional linked FHIR subset, PDF and metadata. Download metadata last for generated file hashes.

Use synthetic inputs only. Metrics describe a patient-level table. SAFE does not sanitise a full longitudinal record. Tokenised exports are pseudonymised and remain linkable.

[Ingestion and reproducibility](docs/safe.md) · [Privacy limitations](PRIVACY_LIMITATIONS.md) · [Validation and remaining issues](HACKATHON_VALIDATION_REPORT.md)

## Theme 2 · PRAJÑA UNDERSTAND

Use the full Python 3.11 environment below. In **Clinical Intelligence → PRAJÑA Understand**, choose **Open synthetic demo** for four fictional cases and geometric illustrations. Browse READ, SEARCH, FORM, DESCRIBE and LINK. DESCRIBE also opens individual still WebPs without scoring them.

For the audited archives, run `python -m prajna.understand "/path/to/folder"` from the project root, then **Open local index**. This reads a sample and writes a private local manifest. Add the optional `--cases` companion for text and case links. The supplied inventory lists WebP entries only. Clinical retrieval and figure relationships remain unverified on the original collection.

[Setup and mapping format](docs/understand.md) · [Ingestion status](THEME2_INGESTION_REPORT.md) · [Evaluation](THEME2_EVALUATION.md) · [Regression evidence](THEME2_TEST_REPORT.md)

## Start the app

From the repository root, with Python 3.11 installed, run the following once. Prepare the environment while online. The requirements include the MiniLM embedding weights. The final setup command installs the separate chest X-ray model. On Linux x86-64 install the CPU builds of PyTorch and Torchvision first to avoid CUDA downloads. On Apple Silicon use a native arm64 Python and skip the Linux-only line.

```sh
python3.11 -m venv .venv
# Linux x86-64 only
.venv/bin/python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
# All platforms
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m prajna.vision.install
```

For optional English OCR, install Tesseract with English language data. Before disconnecting, check [MiniLM](docs/clinical.md#offline-setup) and the [chest classifier](docs/vision.md#install-and-verify). The running app never downloads model weights. Missing chest weights disable scoring while leaving the image viewer and other engines available.

Start each session with the following command from the same directory.

```sh
.venv/bin/python -m streamlit run app.py
```

Open http://127.0.0.1:8501 on the machine running Streamlit. For a cloud session, use its Cloud desktop browser. Stop with Ctrl+C. The prebuilt interface, fonts, icons and illustration are included. Running the app requires neither Node nor an API key.

## Try the workflow

1. Choose **New project** and enter a non-identifying name.
2. Select **Import data**, download the sample CSV and drop it into the upload area. You can also use [samples/synthetic.csv](samples/synthetic.csv).
3. Choose **Import dataset**. The project should show four rows and three columns. Importing the same content again in the same project should show a duplicate warning.
4. Return to **Overview** for the recent activity and dataset health panels. A successful import validates structure only. Only completed assessments count towards processing metrics. A composite quality score remains unavailable.
5. Use **Search workspace** (⌘ K or Ctrl+K) to find a page, project or filename. Open **Workspaces** to delete a file or project with confirmation.

## Run a privacy demonstration

1. Open **Data Import** and download the [privacy demo CSV](samples/privacy-demo.csv). Upload it to a project and choose **Open privacy** beside the dataset.
2. Review the column profile and choose **Review columns**. Verify that name, ID and email are marked as direct. Check that age uses intervals of 10 and the postal prefix length is 3.
3. Leave the optional stable tokens off for this example. Set **Target k** to 3, enable **Remove groups smaller than k** and choose **Run assessment**.
4. Compare risk and utility. The synthetic example starts with ten singleton groups. Generalisation produces groups of four, four and two. Removing the last group retains 80% of rows and raises minimum k to 4. Diagnosis has minimum distinct l of 2 and maximum categorical t of 0.25 in the retained rows.
5. Inspect the transformed output. Open **Export results** to download a PDF. Acknowledge the residual risks to enable CSV and JSON downloads. Revisit the latest results from **Reports**.

Direct fields are removed. A reviewer correcting an automatic direct-identifier suggestion must explicitly confirm a false positive before retaining the field. Stable tokens enable linkage across exports, making that output pseudonymised. A passing k threshold alone cannot ensure anonymity.

[Configuration screenshot](docs/privacy-config.png) · [Assessment screenshot](docs/privacy-assessment.png) · [Example PDF](docs/privacy-demo.pdf) · [Metric definitions and limitations](docs/privacy.md)

## Try Clinical and Knowledge

1. Open **Clinical Intelligence → Clinical notes**. Choose **Load TXT** and select [the synthetic note](samples/clinical-demo.txt). Choose **Extract entities**.
2. Compare mentions with their source phrases. Check that fever is negative, migraine uncertain and hypertension historical. Edit a classification, choose **Apply review**, then download **Clinical JSON**. For a persistent review, use **Data Import** to put the TXT in a project and choose **Open clinical**.
3. Inside Clinical, select **PRAJÑA Knowledge**. Choose [the synthetic handbook](samples/reference-demo.pdf), confirm permission and select **Index document**. Wait for the reference to appear in the library. **Cancel indexing** is available until saving starts. It takes effect after the current processing step.
4. Ask “How is high blood pressure managed?” Expand the surrounding passage and compare the answer with **PDF page 3**, Cardiology, Management. Then ask “What dose is used for hypertension?” The demo has no dosage evidence.

[Clinical workspace](docs/clinical.png) · [Cited search result](docs/knowledge.png) · [Architecture, offline installation and limitations](docs/clinical.md)

## Try Vision with a synthetic image

1. Open **Multimodal Vision**. Choose [the synthetic chest phantom](samples/chest-phantom.png), select **Chest X-ray · PA / AP or phantom demo**, confirm the input and choose **Prepare image**. Check that the viewer says **Synthetic phantom**. This geometric test image has no clinical meaning.
2. Inspect the original preview, contrast view and square crop. Choose **Run chest analysis** and select **Effusion** in the score list. Compare the input crop, class activation map and overlay. The bars are uncalibrated experimental scores. Bright areas cannot establish pathology.
3. In **Upload and index**, select [the original teaching cards](samples/radiology-demo.pdf), confirm permission and index once. The shared library also accepts authorised radiology textbooks, papers and guidelines in PDF format.
4. Search the prefilled question “What is effusion?” Verify the excerpt in *Radiology teaching cards*, Chest radiography, Pleura, **PDF page 2**. The citation describes the term and cannot confirm any finding in the image.
5. Try **Vision JSON** and **Overlay PNG**. In a library containing only the demo cards, ask “What is a wrist fracture?” to see the insufficient-evidence response.

[Image viewer](docs/vision.png) · [Scores, activation and citation](docs/vision-analysis.png) · [Model, checksums, safety and test instructions](docs/vision.md)

## Try Data Refinery

1. Open **Data Refinery**, download **Demo CSV**, import it through **Data Import** and choose **Open refinery** in the project. The [synthetic example](samples/refinery-demo.csv) has 12 rows and seven columns.
2. Inspect the profile. Preview removing duplicates under **Clean** and confirm to retain 11 rows. Review terms in **Harmonise**, inspect outliers and explicitly create any derived fields.
3. In **ML preparation**, select **outcome** as target, **subject_id** for grouping, **weight_kg** as numeric and **site** as categorical. Preview and confirm. Review warnings and inspect the downloaded training-only preprocessing configuration.
4. Use **History** to review or undo a step, **Export** for selected-column CSV or JSON, train/test CSV and JSON reports, and **Reports** to reopen a saved assessment.

See the [Refinery guide and architecture](docs/refinery.md), [workspace screenshot](docs/refinery.png) and [dependency and license inventory](docs/dependencies.md). Refinery adds no new installation steps. Leakage checks are heuristic. A split does not establish clinical validity or future performance.

## Supported inputs

SAFE accepts one supported Synthea ZIP up to 24 MiB in its own workspace. The [archive guide](docs/safe.md) lists the expansion, schema and patient limits.

Refinery uses validated project CSV and flat JSON files, up to 1.5 million working cells. Optional explicit snapshots can bring in the current Privacy export, saved project Clinical mentions or a single Vision score row. Knowledge references can be attached to reviewed mappings. Snapshots are separate project files and survive deletion of the original source. Never assume that transformed data are anonymous.

Vision accepts temporary PNG, JPEG or selected single-frame DICOM files up to 16 MiB and 16 megapixels. It can also open existing project images. Only frontal chest radiographs have model scoring. CT, MRI, ultrasound and histopathology have image viewing and preprocessing only. Use no identifiable images. In a hosted session, use synthetic inputs only.

Clinical accepts pasted notes and UTF-8 TXT up to 50,000 characters and 500 mentions. Knowledge accepts authorised PDFs up to 30 MiB and 1,000 pages through its own upload form. The following limits apply to **Data Import** for projects.

One non-empty file per import, up to 5 MiB. Validation runs in memory on the Streamlit host. A new project and its first file are saved together or rolled back together.

| Format | Accepted input |
| --- | --- |
| CSV | UTF-8, comma-separated, unique nonblank headers and matching row widths |
| JSON | UTF-8, one flat object or an array of flat objects with named fields |
| TXT | Nonblank UTF-8 text |
| PNG, JPG, JPEG | Decodable still images, up to 16 megapixels |

Tables support 1–50,000 records and up to 256 fields. These checks do not establish medical validity, remove identifiers or scan for malware.

## Architecture and data handling

- `app.py` mounts a Streamlit v2 component and handles its commands. The browser receives project and file metadata, the selected table's profile and preview, assessment results and requested downloads. File contents are sent to the Streamlit host during upload.
- `prajna/validation.py` checks filenames, limits and file structure. `prajna/store.py` manages SQLite transactions, SHA-256 duplicate checks within each project and cascading deletion.
- `prajna/privacy/` separates profiling, transformation, metrics, reporting and orchestration. The app adds a `privacy_runs` table to existing databases at startup. The latest plan per file replaces the previous assessment. The source stays unchanged.
- `prajna/privacy/safe/` adds bounded archive adapters and a patient-level release policy. SQLite stores completed aggregate receipts in `safe_runs`. The archive and patient rows stay out of this table. Protect the local key file and database.
- `prajna/clinical/` handles source spans, reviewed annotations, PDF extraction, optional OCR and local semantic search. SQLite stores reviews, reference metadata, extracted passages and embeddings. FAISS searches the saved vectors on CPU. Knowledge returns source excerpts with physical PDF page numbers. No generative model is required.
- `prajna/vision/` handles temporary image decoding, preprocessing, DenseNet-121 inference and class activation maps. It uses the existing Knowledge pipeline for reference retrieval. `prajna/local_models.py` serialises inference and releases the previous network before loading another.
- `prajna/refinery/` separates profiling, cleaning, harmonisation, features, statistics, ML preparation, exports, transfers and command handling. The additive SQLite migration creates `refinery_steps` for confirmed operations and `refinery_sources` for snapshot provenance. Current results are rebuilt from immutable imports. Back up the database before migrating.
- The default database is `.data/workspace.sqlite3`. Override its path with `PRAJNA_DB`. Original project file bytes including metadata are stored unencrypted on the host. In cloud sessions this is the cloud computer. Keep the database outside `static/` and out of source control. Deletion removes database records, with no guarantee of erasure from snapshots, backups or memory.
- `ui/` contains Preact source, styles, the npm lockfile and the prebuilt `workspace.js`. Static assets are in `static/`, with dependency notices in `licenses/`. The brain illustration is decorative, generated artwork.
- Recent activity is derived from existing projects, files and latest privacy assessments. Deleting an item also removes its activity. System status reflects the last server response. Use **System online → Refresh** for a new snapshot. Browser theme is stored locally.
- Streamlit usage telemetry is disabled. All inference uses local files. No cloud AI service or external API is used.

## Development and checks

To edit the component, install Node.js (tested with 24) and run these commands. Commit the rebuilt bundle alongside JSX changes. Refresh the browser after changes because server file watching is disabled.

```sh
npm ci --prefix ui
npm run build --prefix ui
```

Install the Vision weights as above before the full test run. Run the tests from the repository root. Skip the Chromium download if the system already provides a `chromium` executable.

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
```

Place the four original Theme 1 archives in `.data/synthea` or configure `PRAJNA_SAFE_DIR` before testing. Four acceptance cases and a large STU3 upload test depend on these files and skip when unavailable. See [SAFE verification](HACKATHON_VALIDATION_REPORT.md).

The tests use temporary databases. The browser suite starts its own server on a free loopback port and checks navigation, search, appearance, file selection, drag and drop, failed imports, persistence and deletion. It also checks CSV and JSON privacy workflows, all three download formats, page errors, synthetic marker leakage in default logs and off-host HTTP requests during the tested flows.

Clinical tests cover entity and assertion rules, corrections and persistence. Knowledge tests use real local embeddings and FAISS, a cold start with network calls blocked, synthetic PDFs, page citations, an unsupported question and an English scan. Install English Tesseract to run the scan test. Without it, that test skips. Browser tests also exercise clinical review, JSON download, PDF indexing, retrieval and deletion.

The [Milestone 5 Linux quality gate](docs/refinery.md#recorded-linux-quality-gate) passed all 283 tests, including 87 Refinery backend tests and 21 Chromium tests. No tests failed or skipped.

The [Milestone 4 quality gate](docs/vision.md#milestone-4-linux-results) verified all 190 original tests and added three upload safety cases. The final Linux run passed 193 tests, including 40 Vision tests and 18 Chromium integration tests. No tests failed or skipped.

The [Milestone 3 quality gate](docs/clinical.md#milestone-3-quality-gate) passed 151 tests on Linux, including 16 Chromium integration tests, with no failures or skips. These checks used synthetic fixtures.

## Milestones and limitations

| Status | Scope |
| --- | --- |
| Complete · 1 | Dashboard, ten destinations, search, themes, local projects, validated imports, database persistence and deletion |
| Complete · 2 | CSV and flat JSON privacy assessments, editable classifications, suppression, generalisation, statistical checks, utility comparison and CSV, JSON and PDF downloads |
| Complete · 3 | Clinical note review and JSON export, local Knowledge library, PDF and OCR extraction, semantic retrieval and page-cited excerpts |
| Complete · 4 | Vision image viewer, experimental frontal chest X-ray scores and overlays, shared radiology references, JSON and PNG exports |
| Complete · 5 | Refinery, reviewed research snapshots, reproducible splits, training-only preprocessing and readiness reports |
| Remaining · 6 | Expanded cross-engine reports and model management |

Clinical uses a limited English vocabulary and context rules. The general-purpose embedding model and answer filters can miss relevant passages or surface irrelevant ones. Verify every excerpt against the original. Model Management shows local installation status. Linux Chromium viewport checks cover 390–1440 px for the dashboard and include a tablet-width privacy workflow. Native Safari, a physical iPad and fully disconnected Apple M3 operation still need verification. A browser reload returns to Overview and clears unsaved input. There is no concurrent editing or multi-user access control.
