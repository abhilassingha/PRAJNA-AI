# PRAJÑA AI · प्रज्ञा

A medical data research workspace. Milestone 1 covers the dashboard, project management, file validation and local storage.

**Use synthetic data only.** This single-user prototype has no sign-in, encryption at rest, de-identification or clinical validation. Anyone with access to the running app can manage all projects. It makes no compliance or diagnostic claims.

![PRAJÑA AI overview in dark mode](docs/dashboard.png)

[View the light theme at tablet width](docs/tablet.png)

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
4. Return to **Overview** for the recent activity and dataset health panels. A successful import validates structure only. Processing counts remain zero and the quality score stays unavailable until an engine runs.
5. Use **Search workspace** (⌘ K or Ctrl+K) to find a page, project or filename. Open **Workspaces** to delete a file or project with confirmation.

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

- `app.py` mounts a Streamlit v2 component and handles its commands. The browser gets project and file metadata. File contents are sent to the Streamlit host during upload.
- `prajna/validation.py` checks filenames, limits and file structure. `prajna/store.py` manages SQLite transactions, SHA-256 duplicate checks within each project and cascading deletion.
- The default database is `.data/workspace.sqlite3`. Override its path with `PRAJNA_DB`. Original bytes including metadata are stored unencrypted on the host. In cloud sessions this is the cloud computer. Keep the database outside `static/` and out of source control. Deletion removes database records, with no guarantee of erasure from snapshots, backups or memory.
- `ui/` contains Preact source, styles, the npm lockfile and the prebuilt `workspace.js`. Static assets are in `static/`, with dependency notices in `licenses/`. The brain illustration is decorative, generated artwork.
- Recent activity is derived from existing projects and files. Deleting an item also removes its activity. System status reflects the last server response. Use **System online → Refresh** for a new snapshot. Browser theme is stored locally.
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

The tests use temporary databases. The browser suite starts its own server on a free loopback port and checks navigation, search, appearance, file selection, drag and drop, failed imports, persistence and deletion. It also checks for page errors and off-host HTTP requests during the tested flows.

## Milestones and limitations

| Status | Scope |
| --- | --- |
| Complete · 1 | Dashboard, ten destinations, search, themes, local projects, validated imports, database persistence and deletion |
| Partial | Engine workspaces list matching file formats. The reports and model pages describe availability. None run processing yet. |
| Next · 2 | Privacy Engine with editable column classification, suppression, generalisation, privacy and utility comparisons, export and residual risk guidance |
| Remaining · 3–6 | Clinical text extraction, image dataset refinery, multimodal retrieval, integrated reporting and model management |

No known failing Milestone 1 tests. Linux Chromium viewport checks cover 390–1440 px. Native Safari, physical iPad and fully disconnected Apple M3 operation still need verification. This is designed for small demonstrations. A browser reload returns to Overview and clears unsaved input. There is no concurrent editing or multi-user access control.
