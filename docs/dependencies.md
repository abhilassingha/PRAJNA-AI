# Dependencies and licensing considerations

Milestone 5 adds no external package, network service or model. Refinery uses Python 3.11 standard modules including SQLite, existing NumPy, the existing Streamlit component and Preact bundle. The project pins direct Python requirements in [requirements.txt](../requirements.txt) and [requirements-dev.txt](../requirements-dev.txt). [The UI lockfile](../ui/package-lock.json) records frontend package versions. Check the actual wheels, native libraries, model cards and notices for your deployment. This inventory is not legal advice or a redistribution clearance.

SAFE adds hardened XML parsing and reports local memory at launch. The [SAFE-only dependency list](../requirements-safe.txt) is a subset for the same app without the optional ML and imaging dependencies.

## Direct runtime, tooling and assets

| Component | Use and terms |
| --- | --- |
| Python 3.11, SQLite | Interpreter and local storage. Preserve applicable PSF notices. SQLite core is public domain. |
| Streamlit 1.68.0 | Web app and component host, Apache-2.0 |
| NumPy 2.4.6 | Numeric summaries, correlation, quartiles, histograms and array handling. BSD-3-Clause plus bundled notices including 0BSD, MIT, Zlib and CC0 |
| Pillow 13.0.0 | Image operations, MIT-CMU |
| defusedxml 0.7.1 | C-CDA parsing with DTDs, entities and external resources forbidden. PSF-2.0 |
| psutil 7.2.2 | Local memory check in the launcher, BSD-3-Clause |
| ReportLab 5.1.3 | Privacy PDF generation, BSD-style |
| PyMuPDF 2.2 | PDF ingestion, dual AGPL-3.0 or Artifex commercial terms. Evaluate network-use and corresponding-source obligations before hosting or distribution. Obtain suitable commercial terms if applicable. |
| faiss-cpu 1.16.1 | Local vector search, MIT |
| torch 2.8.0 and torchvision 0.23.0 | CPU inference, BSD-style terms and bundled third-party notices |
| transformers 4.57.6, sentence-transformers 5.7.0 and safetensors 0.8.0 | Local model loading, embeddings and serialization, Apache-2.0 |
| gt-all-minilm-l6-v2 0.1.0 | MIT packaging. Its bundled MiniLM weights have separate Apache-2.0 terms per the package documentation. |
| pydicom 3.0.1 | DICOM reader, MIT |
| TorchXRayVision v1 DenseNet checkpoint | Separately installed model asset. Check [upstream terms](https://github.com/mlmed/torchxrayvision), attribution, and the model and training data restrictions before use or redistribution. Conversion to safetensors grants no additional rights. The upstream Python package is not required by the app. |
| Tesseract and English OCR data | Optional local OCR. Tesseract is Apache-2.0. Check terms of the selected language files. |
| Preact and lucide-preact | UI runtime and icons. MIT and ISC respectively. Retain the [included notices](../licenses/), including any applicable icon attribution. |
| Inter and Noto Sans Devanagari via Fontsource | Bundled fonts under SIL OFL-1.1. Retain notices and respect reserved font names. |
| Node.js, npm, esbuild including platform binary, Prettier | Development and bundling. Node.js, esbuild and Prettier are MIT with applicable third-party notices. npm CLI uses Artistic-2.0. |
| pytest 9.2.0, Playwright 1.66.0, pypdf 7.4.0 | Test runner, browser automation and PDF assertions. MIT, Apache-2.0 and BSD-3-Clause respectively. Chromium has BSD-style and third-party terms. |

## Transitive Python packages

The following inventory is based on installed Linux CPU environment metadata. Resolution can differ across platforms. Transitive packages are not individually pinned by this project.

| Terms or review item | Packages |
| --- | --- |
| MIT or MIT-style | PyYAML, anyio, attrs, charset-normalizer, filelock, h11, iniconfig, jsonschema, jsonschema-specifications, narwhals, onnxruntime, pluggy, referencing, rpds-py, tabulate, urllib3 |
| BSD variants | Jinja2, MarkupSafe, Pygments, altair, click, cloudpickle, fsspec, idna, itsdangerous, joblib, mpmath, networkx, pandas, protobuf, python-dateutil, scikit-learn, scipy, starlette, sympy, threadpoolctl, uvicorn, websockets |
| Apache-2.0 | flatbuffers, hf-xet, huggingface_hub, pyarrow, pydeck, python-multipart, requests, tokenizers, tzdata, watchdog |
| MPL-2.0 | certifi. Check file-level copyleft for redistributed changes. |
| Other or combined | greenlet (MIT and PSF), packaging (Apache or BSD), regex (Apache and CNRI-Python), tqdm (MPL and MIT), typing_extensions (PSF) |
| Verify with publisher | pymupdf4llm and pymupdf_layout had no explicit license metadata in the installed distributions. Confirm applicable Artifex and model terms before redistribution. |

Retain copyright and license notices, applicable Apache NOTICE material, disclaimers and required modification notices. Check native library and bundled binary terms separately. Users must have permission to index, quote and redistribute their own documents and datasets.
