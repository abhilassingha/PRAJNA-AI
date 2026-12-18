# PRAJÑA UNDERSTAND · Local case and figure review

UNDERSTAND runs in the existing Clinical Intelligence workspace. It uses the Streamlit command bridge, Preact interface, Clinical mention and review rules, Knowledge encoder and synonym list, and Vision raster validation. SAFE, project import, reference PDFs and chest scoring keep their existing data paths.

## Try the workflow

Use a private folder outside cloud sync. A full installation needs native Python 3.11 and the packages in `requirements.txt`. The SAFE-only installation lacks the search dependencies. If a working full environment already exists, activate it and skip installation. For a new environment run these commands from the folder containing `app.py`.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'from PIL import features; print("WebP", features.check("webp"))'
./start.command
```

Open the loopback URL printed by Streamlit. Select **Clinical Intelligence → PRAJÑA Understand → Open synthetic demo**. The first use builds a separate four-case demo locally. The included MiniLM wheel supplies model files after installation. No external inference service, Vision checkpoint, OCR or LLM is required for this workflow.

1. **READ** — Select a case. Review the original text, source offsets, type, assertion and context. Select a non-overlapping phrase to add it. Edit or remove suggestions and save the review. Positive indicates an unqualified mention, Negative indicates absence by wording and Hypothetical marks a conditional context. Historical and Uncertain remain distinct. Save edits before leaving Clinical.
2. **SEARCH** — Try *wheezing and difficulty breathing*. Open the source case or a confirmed figure. The line number addresses the companion JSONL file. Character offsets are zero-based Unicode code points with an exclusive end in the decoded case text.
3. **FORM** — Inspect the age in years, explicitly stated sex, diagnosis, treatment and outcome alongside each evidence sentence. Export the local QuestionnaireResponse-shaped JSON draft. It includes nonstandard evidence fields, provenance and missing markers. It has no FHIR profile validation. The export contains source excerpts. Treat it as sensitive.
4. **DESCRIBE** — Select an indexed figure or use **Open WebP** for a local still up to 5 MiB. The latter works without an index. The viewer shows dimensions, source caption and available companion type, subtype and body region. Unknowns stay unknown. The decoder creates a fresh PNG preview without embedded metadata. It cannot remove identifying pixels. No classifier or diagnosis runs here.
5. **LINK** — Select a case to inspect its confirmed figures, or search the linked subset and open the cited figure. Return from a figure to its linked case. This follows explicit relationships from text retrieval. There is no visual similarity model or lesion localisation.

## Import PMC archives without moving them

Activate the same full environment in another terminal. Point at the folder containing one or both original files. The search recurses beneath that folder, ignores common environment and build folders, and rejects duplicate archive names. The default is `data/theme2` or `PRAJNA_THEME2_DIR`. The named Mac folder is an example. Use the actual location if different.

```sh
source .venv/bin/activate
SOURCE="$HOME/Desktop/PRAJNA-AI main 2"
python -m prajna.understand "$SOURCE"
```

Select **Open local index** after the import. No source ZIP goes through the browser widget. The first pass processes the first two WebP members per directory in archive order. This gives coverage across folders, with no guarantee of clinical representativeness. Inspect the private manifest, rejected entries, captions and source permissions before scaling. Without a companion, use DESCRIBE and the filename filter. No narratives, case IDs or reference captions are inferred from filenames.

To include an authorised companion supplied separately, use the following options. Omit `--cases` for an image-only full run.

```sh
python -m prajna.understand "$SOURCE" --cases "/path/to/cases.jsonl" --per-folder 2 --case-limit 40 --batch 4
python -m prajna.understand "$SOURCE" --cases "/path/to/cases.jsonl" --full --batch 8
```

- The CLI checks each original against the SHA-256 in the supplied [inventory](../PMC_AUDIT.json) and repeats hashing after reading. Use `--allow-other-version` only for a deliberately different, trusted test or authorised release. The report records mismatches. Keep originals in place for later viewing. Individual previews reopen the ordinal and compare its path and payload digest.
- A truncated companion disables all confirmed links because further rows might conflict. Increase `--case-limit` to include the whole companion for link checks, even with a small image sample. The default case limit is 40, or 100,000 with `--full`. Unmatched references on samples can point outside the sample.
- Use `--complete` only with both archives, `--full` and independently confirmed complete case-to-figure coverage. This explicit operator declaration permits orphan counts. Otherwise orphans remain unknown. Repeated payloads count additional byte-identical members after the first occurrence. Visual near-duplicates are outside scope.
- To cancel a CLI build, press Control-C. Completed versions are preserved. A restart rebuilds the index from the beginning. Failed builds do not replace the active pointer. Each successful build gets its own review history. Reopening the local index in the app selects the current version. Old versions stay on disk.

## Companion data contract

This is an adapter format for authorised source records. The native publisher schema was unavailable. Provide UTF-8 JSON Lines, one case per line, with LF line endings in the decoded text. Each case requires a unique case ID, article ID and narrative. Use the following synthetic example only as a format guide.

```json
{"case_id":"example-1","article":"PMC300001","text":"See Figure 1.","figures":[{"archive":"PMC3.zip","path":"PMC3/PMC30/PMC300001_demo1_undivided_1_1.webp","figure":"demo1","reference":"Figure 1","caption":"Synthetic illustration.","type":"Illustration","subtype":"Geometric marker","confirmed":true}]}
```

- Keep source case boundaries. Use ASCII letters, numbers, periods, hyphens and underscores in case IDs, up to 100 characters. Article IDs use PMC followed by digits. Use local non-identifying keys. Never infer a case from an article.
- Figures are optional. `archive` and exact member `path` are required for a figure claim. The basename consists of the candidate article prefix, figure stem, letter or undivided marker, and two numeric tokens separated by underscores. Stems may contain underscores. The numeric tokens have no assumed clinical meaning.
- Supply `confirmed: true` only for an independently checked source association. A link also requires one matching archive member, one claim, a decoded image, identical article and stem, a nonempty caption and a literal figure reference in the narrative. A contradictory leading figure number in the caption blocks the link. The importer cannot verify that the attestation itself is truthful. Ambiguous or unsupported associations remain excluded. Type, subtype and region are optional source labels.
- Limits include 512 KiB per line, 1 GiB per companion, 50,000 characters and 500 recognised mentions per case, 100 figures per case, and single-line captions up to 4,000 characters. Use an authorised conversion step for other formats. No automatic publisher-specific conversion is claimed.

## Storage, safety and performance

The default output is `.data/workspace.sqlite3.understand/local/`. An alternate `PRAJNA_DB` changes the directory to that database path plus `.understand`. Set the same value for CLI and app. The adjacent `demo/` tree is separate. The local `CURRENT` file identifies a release with a private SQLite database, `manifest.jsonl` and aggregate `ingestion.json`. Each manifest row records archive, member ordinal, path, candidate article, figure stem, marker, SHA-256, dimensions and status. Only supported links expose associated case, caption, reference and metadata in this file. Other claims remain in the private database for reconciliation. Browser lists are paged by 20. Filter by case ID, candidate article ID or member path.

Source text, references, file paths and annotations are stored locally without encryption. Share no private releases, screenshots or exports. The database is workspace-wide and outside project deletion. Use an access-controlled machine. Keep backups of reviewed releases. This single-user research tool has no authentication or clinical validation.

Each standard ZIP is limited to 1 GiB, a 16 MiB central directory, 50,000 entries and 2 GiB of declared payload. ZIP64, encryption, traversal, symlinks and unsupported codecs are rejected. Only stored or DEFLATE entries are accepted, with a 16 MiB member cap and expansion checks. Selected images are streamed individually with ZIP CRC verification and decoded one at a time. Stills require sides of 32–8192 pixels and at most 16 megapixels. Other files are counted and skipped. Unselected members do not get a fresh CRC or decode check during a sample.

On a memory-constrained system start with a small sample and batches of 4. The batch option accepts 1–16. MiniLM is loaded lazily on CPU using the shared exclusive model loader. Passage windows use 210 tokens with a 36-token overlap. Normalised 384-dimensional float32 vectors take 1,536 bytes each before SQLite overhead. Each question scans passages in exact FAISS inner-product shards of at most 2,048 vectors. Search time grows with corpus size. It uses the best passage per case and returns up to ten cases meeting an exploratory cosine cutoff of 0.25. This is a ranking heuristic. Negated and hypothetical mentions can rank highly. No relevance or confidence calibration has been performed.

The English rules have limited vocabulary and sentence scope. They can miss abbreviations, misattribute family history or merge statements. FORM is a separate rule pass over source wording and considers mention qualifiers. Editing an entity does not directly edit a form field. “Not stated” means no supported value was extracted. Review the full narrative, including conflicting values, before use. No hardware-specific performance is claimed for the Apple M3.

## Reproduce tests

Use `requirements-dev.txt`, the [existing project setup](../README.md), Chromium, Tesseract with English, installed Vision weights and the four original Synthea ZIPs in `PRAJNA_SAFE_DIR` for full coverage. Run `python -m pytest -q tests/test_understand.py` for the new unit and integration checks, `python -m pytest -q tests/test_browser.py -k understand` for the five-workflow browser test and `python -m pytest -q` for the entire suite. Rebuild frontend changes with `npm ci` then `npm run build` inside `ui/`. A prebuilt local bundle is included.
