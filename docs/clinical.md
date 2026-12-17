# PRAJÑA Clinical and Knowledge

Use only synthetic notes and authorised, non-confidential references. This single-user research prototype has no clinical validation. It cannot determine a diagnosis, assess a source's quality or recommend care. Review the original note or document before relying on any extracted information.

## Offline setup

Follow the [Python 3.11 installation steps](../README.md#start-the-app) while online, on the machine that will run Streamlit. Install the development dependencies and Chromium before disconnecting if you plan to run browser tests. No API key or generative language model is needed.

- The pinned third-party PyPI wheel `gt-all-minilm-l6-v2==0.1.0` supplies the Sentence Transformers [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) tokenizer, configuration and weights. The weights are about 87 MiB. Allow additional space for PyTorch and other dependencies. No weights are committed to this repository.
- The app locates the files through installed package metadata. At first use it checks the safetensors file against SHA-256 `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db`. It also compares the nine runtime configuration and tokenizer files with their SHA-256 entries in the installed wheel record. This detects accidental file corruption. It does not independently authenticate the wheel. The loader requires local files, disables Hub access and remote code, and shares one lazily loaded CPU model per process. Model Management checks file presence. Run the command below to exercise the loader and verify the weights.
- English OCR is optional. Install Tesseract and its English data on the host before starting Streamlit. For example, use `brew install tesseract` on macOS or the packages `tesseract-ocr` and `tesseract-ocr-eng` on Debian. Check that `tesseract --list-langs` includes `eng` and restart the app after installation.
- CPU inference is used on all machines. Use native Python 3.11 and arm64 wheels on Apple Silicon. Linux x86-64 is the tested platform. macOS, Metal acceleration and Safari have not been verified.
- Check distribution and deployment rights for your documents, model and dependencies, including PyMuPDF's AGPL or commercial licensing.

From the repository root, disconnect external networking and keep loopback available. The first command should print `(1, 384)`.

```sh
.venv/bin/python -c 'from prajna.clinical.model import encode; print(encode(["Synthetic offline check"]).shape)'
.venv/bin/python -m streamlit run app.py
```

Open http://127.0.0.1:8501 and follow [the synthetic demo](../README.md#try-clinical-and-knowledge). If the model is absent or fails verification, reinstall the pinned wheel from a trusted package source before going offline. Notes and Privacy do not load the embedding model. OCR requires a local Tesseract installation only when requested.

## Clinical notes and review

**Clinical Intelligence → Clinical notes** supports pasted text, temporary UTF-8 TXT uploads and TXT files already imported into a project. Use up to 50,000 characters and 500 mentions per note. Project imports can store larger files, which must be split before clinical extraction.

1. `prajna/clinical/notes.py` matches the longest entries in a small English vocabulary. It retains the source phrase, surrounding evidence and zero-based character offsets with an exclusive end. The analysed text uses LF line endings. Categories cover symptoms, diseases, medications, investigations, procedures and anatomy.
2. Local cues suggest an assertion for each mention. Positive means the rules found no overriding qualifier. Negative marks a denial or absence, uncertain covers possibilities and tentative plans, and historical marks past or family history. The summary groups these suggestions and displays selected severity and time phrases when detected.
3. Reviewers can change a type or assertion, remove mentions or select a missed phrase and choose **Add selected phrase**. Selected phrases must occupy distinct source spans of at most 160 characters. The server reconstructs values from source text. It recomputes links from explicit wording between adjacent mentions, such as “Biopsy of the liver”. Links do not establish causation or therapeutic benefit.
4. Choose **Apply review** for a temporary note or **Save review** for a project TXT. **Clinical JSON** exports the current extraction or applied review, source evidence, assertion labels and links. Link indices refer to the zero-based entity array. This export can contain verbatim source text and receives no privacy transformation.

Leaving the workspace or reloading clears temporary edits from the UI. A temporary note goes to the Streamlit host during processing and can remain in session memory. It has no database record. For project TXT files, `clinical_reviews` stores the latest reviewed spans, categories and assertions separately from the original bytes. Deleting the dataset cascades to its review.

**Limitations.** The vocabulary is incomplete. Ambiguous abbreviations, misspellings, unusual sentence boundaries, nested negation, experiencer, chronology and medication status can be misclassified. The system can miss an entity entirely. Each mention gets one status, so overlapping uncertainty and history require manual interpretation. The summary describes mentions, without generating new findings.

## Knowledge ingestion and persistence

**Clinical Intelligence → PRAJÑA Knowledge** is one library shared across projects on the host. Use the dedicated PDF form for authorised textbooks, papers and guidelines. Keep the source PDF for verification. The app stores its extracted content and vectors in SQLite. It does not archive the original PDF.

- The UI requires permission for each upload. `app.py` routes commands to `prajna/clinical/service.py`. The Streamlit message limit accommodates a base64-encoded 30 MiB PDF. The separate project importer retains its 5 MiB limit.
- `documents.py` uses PyMuPDF to read physical pages in sequence. Page 1 is the first PDF page, including any cover. Blank pages count. Printed labels, Roman numerals and chapter-local numbering can differ. Title preference is the supplied title, embedded title, then filename stem. Outline entries and explicit Chapter or Section heading lines supply labels when available. An explicit section heading carries across pages until the outline changes or a new heading supersedes it. Starting a new chapter clears the preceding section. Missing or ambiguous labels can be blank and inferred boundaries can be inaccurate. Existing indexes retain the metadata saved at import. To refresh old heading labels, first confirm you still have the source PDF, then remove and re-index that reference.
- Optional OCR runs English Tesseract via standard input on pages **without extractable text**, with a 25-second limit per page. A text header on a scanned page can prevent OCR. Handwriting, columns, figures, tables, rotated pages and OCR errors can alter ordering, numbers or meaning. Check OCR flags and skipped-page counts.
- Locked, malformed, unreadable, duplicate or oversized documents can be rejected. Limits are 1,000 pages, 150,000 characters per page, 3 million characters per PDF and 8,000 passages per PDF. Split larger references and verify the page numbering in each part. No malware scanning is provided.
- The local tokenizer creates overlapping windows of up to 210 tokens with 36 tokens of overlap, confined to each page and explicit heading block. The UI indicates extraction, then progress in batches of up to 96 passages. The encoder runs in groups of up to 16. OCR and the initial model load can take time before the first progress count.
- `knowledge.py` commits `reference_documents` and `reference_passages` together after embedding. Use **Cancel indexing** during PDF preparation or embedding to discard the pending index. Cancellation takes effect after the running preparation step or embedding batch, which may take time for OCR. Once **Saving index** starts, the write cannot be cancelled. An acknowledged cancellation or failed upload leaves no searchable partial document. SQLite stores the content digest, title, filename, page and passage counts, index version, extracted text, source locations, OCR flags and normalised 384-dimensional float32 vectors. If the model version changes, the UI identifies incompatible documents for removal and re-indexing. Removing a reference deletes the associated passage rows.

## Evidence and citations

The question limit is 600 characters and 250 model tokens. FAISS reconstructs an exact inner-product index from compatible SQLite vectors in a single read transaction. For normalised vectors this yields cosine similarity. The search retrieves up to 12 candidates for the original question and, where applicable, 12 for a second query with a small set of synonyms normalised. Each passage keeps its best score. Loading all vectors per search suits a modest library and consumes more memory and time as the library grows.

The viewer presents up to five passages scoring at least 0.20. An answer excerpt needs a score of at least 0.40 and a punctuated sentence with the question's content terms and additional detail. The filter skips a leading fragment when a chunk begins inside a sentence and rejects several explicit statements of missing evidence. The best qualifying excerpt links to its surrounding passage, source title, filename, available chapter or section and physical page. Quotes are exact substrings of the text extracted from the cited PDF page. Text extraction and OCR can differ from the visible page, including whitespace and reading order. No generated answer or citation is added.

When nothing qualifies, the app states “The uploaded references do not contain sufficient evidence to answer this question.” Related passages may still be shown for manual inspection. This is a retrieval outcome. It does not prove that evidence is absent from the full document.

**Limitations.** The model is general-purpose and the thresholds are heuristics. Similarity scores do not estimate truth or clinical confidence. Wording, page boundaries, line breaks and synonyms can hide support. A matching sentence can be irrelevant or contradicted elsewhere. The system cannot evaluate study quality, resolve conflicts or reliably interpret negation. Check each quoted passage in context.

## Data handling and verification

The default path is `.data/workspace.sqlite3`, configurable through `PRAJNA_DB`. Storage is unencrypted and anyone with app access can search and delete references. In a cloud workspace, “local” means the Streamlit host. Uploads and questions travel from the browser to that host. The app uses no external inference service. Deletion does not guarantee erasure from memory, downloads, backups or snapshots.

After [installing test dependencies](../README.md#development-and-checks), run the following from the repository root.

```sh
.venv/bin/python -m pytest -q tests/test_clinical.py tests/test_knowledge.py
.venv/bin/python -m pytest -q tests/test_browser.py
.venv/bin/python -m pytest -q
```

Synthetic fixtures exercise real embeddings, FAISS, OCR, page boundaries, a cold model load, indexing and search with Python socket connections and DNS blocked, and browser workflows on loopback. The OCR test skips if English Tesseract is missing. The full suite also covers storage, existing Privacy assessments and downloads. These are software checks only.

## Milestone 3 quality gate

The full QA run on Linux x86-64 with Python 3.11.18 passed **151 tests** in 89.17 seconds, with **0 failures and 0 skips**. The counts include each test once.

| Test module | Passed |
| --- | ---: |
| Clinical extraction, assertions, source spans and reviews | 22 |
| Knowledge, PDFs, OCR, local inference and citations | 25 |
| Privacy | 61 |
| Storage and validation | 27 |
| Chromium integration, including Privacy, Clinical and Knowledge | 16 |

- The run used Streamlit 1.68.0, Playwright 1.66.0, Chromium 156.0.8078.79 and Tesseract 5.5.0 with English data. The Clinical and Knowledge workflows ran at 1440 × 1000, 820 × 1180 and 390 × 844. These were headless browser viewports. Physical mobile devices, Safari and Apple M3 operation remain unverified.
- The installed MiniLM 0.1.0 wheel's model files matched their recorded hashes and the weights matched the pinned digest above. Sentence Transformers 5.7.0 and PyTorch 2.8.0+cpu produced normalised 384-dimensional vectors for FAISS CPU 1.16.1. Missing model files, damaged weights and altered configuration files produced controlled errors.
- The cold subprocess loaded the model, indexed the demo and retrieved PDF page 3 with Python network access blocked. A separate Linux trace of the indexing and retrieval process recorded zero connection attempts. The monitored suite observed no nonlocal Python network calls, off-host HTTP or WebSocket requests from the tested pages, or browser console errors.
- Synthetic marker checks found no source marker in the captured server output or browser console. The example file checksums stayed unchanged. Tests also verified that saving a TXT review and exporting Privacy results preserved source bytes in SQLite. These checks cover the exercised paths and default logging configuration.
- The citation tests compared excerpts with extracted page text across different documents, blank pages and deletion. The suite verified cancellation before the final database write, rejection of invalid uploads, and abstention on unsupported questions. These results do not establish clinical accuracy or guarantee the safety of arbitrary PDFs.
