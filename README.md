# PRAJÑA AI · प्रज्ञा

A medical data research workspace. Milestone 2 adds PRAJÑA Privacy to the existing dashboard, projects and validated imports.

**Use synthetic data only.** This single-user prototype has no sign-in, encryption at rest or clinical validation. Anyone with access to the running app can manage all projects. It makes no compliance or diagnostic claims.

![Milestone 1 dashboard in dark mode](docs/dashboard.png)

[View the Milestone 1 light theme at tablet width](docs/tablet.png)

## Start the app

From the repository root, with Python 3.11 installed, run the following once. Installing dependencies requires internet access.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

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

## Supported inputs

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
- The default database is `.data/workspace.sqlite3`. Override its path with `PRAJNA_DB`. Original bytes including metadata are stored unencrypted on the host. In cloud sessions this is the cloud computer. Keep the database outside `static/` and out of source control. Deletion removes database records, with no guarantee of erasure from snapshots, backups or memory.
- `ui/` contains Preact source, styles, the npm lockfile and the prebuilt `workspace.js`. Static assets are in `static/`, with dependency notices in `licenses/`. The brain illustration is decorative, generated artwork.
- Recent activity is derived from existing projects, files and latest privacy assessments. Deleting an item also removes its activity. System status reflects the last server response. Use **System online → Refresh** for a new snapshot. Browser theme is stored locally.
- Streamlit usage telemetry is disabled. The dashboard uses local assets and no AI or third-party data services.

## Development and checks

To edit the component, install Node.js (tested with 24) and run these commands. Commit the rebuilt bundle alongside JSX changes. Refresh the browser after changes because server file watching is disabled.

```sh
npm ci --prefix ui
npm run build --prefix ui
```

Run the tests from the repository root. Skip the Chromium download if the system already provides a `chromium` executable.

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
```

The tests use temporary databases. The browser suite starts its own server on a free loopback port and checks navigation, search, appearance, file selection, drag and drop, failed imports, persistence and deletion. It also checks CSV and JSON privacy workflows, all three download formats, page errors, synthetic marker leakage in default logs and off-host HTTP requests during the tested flows.

## Milestones and limitations

| Status | Scope |
| --- | --- |
| Complete · 1 | Dashboard, ten destinations, search, themes, local projects, validated imports, database persistence and deletion |
| Complete · 2 | CSV and flat JSON privacy assessments, editable classifications, suppression, generalisation, statistical checks, utility comparison and CSV, JSON and PDF downloads |
| Next · 3 | Clinical text extraction with evidence, assertion status and structured exports |
| Remaining · 4–6 | Dataset refinery, multimodal retrieval, cross-engine reports and model management |

The other engines and model management remain planned. Linux Chromium viewport checks cover 390–1440 px for the dashboard and include a tablet-width privacy workflow. Native Safari, a physical iPad and fully disconnected Apple M3 operation still need verification. A browser reload returns to Overview and clears unsaved input. There is no concurrent editing or multi-user access control.
