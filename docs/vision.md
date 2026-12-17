# PRAJÑA Vision

Vision is a research and teaching workspace inside the existing Streamlit application. The [guided demonstration](../README.md#try-vision-with-a-synthetic-image) uses a geometric phantom and original teaching cards. Neither the phantom nor its scores have clinical meaning. Do not use the results for diagnosis, triage or treatment. Qualified readers must review original studies.

[Upload and preprocessing](vision.png) · [Activation map and cited reference](vision-analysis.png)

## Install and verify

Follow the [Python 3.11 setup](../README.md#start-the-app). The Python dependencies install MiniLM with its tokenizer and weights. For the separate chest classifier, run this once from the repository root while online.

```sh
.venv/bin/python -m prajna.vision.install
```

The installer downloads only the [official TorchXRayVision v1 checkpoint](https://github.com/mlmed/torchxrayvision/releases/download/v1/nih-pc-chex-mimic_ch-google-openi-kaggle-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt). For a disconnected host, prepare the Python environment first, copy that file from a trusted machine and supply its path.

```sh
.venv/bin/python -m prajna.vision.install --checkpoint /path/to/downloaded-checkpoint.pt
```

The source checkpoint is an older serialized PyTorch module. The installer checks its pinned hash **before** decoding, permits only the known module and tensor types, checks every tensor against the target architecture and verifies the converted checksum before replacing the installed file. The application only loads the converted safetensors file. Neither set of weights is tracked in Git.

| File | SHA-256 |
| --- | --- |
| TorchXRayVision `densenet121-res224-all`, v1 source checkpoint, 28,382,008 bytes | `56524913dd16a906422e8d8b66a7a5c46be1d82eb7ac012d8103776f1aa68899` |
| Installed `.data/models/xrv-all-v1.safetensors`, 28,282,896 bytes | `90a0bd9b716c24f9c458433d8367cd3af852a9012433ed03be4bbd85d5729952` |
| Sentence Transformers `all-MiniLM-L6-v2`, `gt-all-minilm-l6-v2==0.1.0` | `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db` |

These hashes identify the files used during development. They do not authenticate the publisher. Review the [upstream project](https://github.com/mlmed/torchxrayvision), applicable model and dataset terms, and the [Knowledge dependencies](clinical.md#offline-setup) before use or distribution.

Disconnect external networking, leave loopback enabled and verify the local files. The first command below runs real inference on the synthetic fixture. Expect 18 scores and 18 maps of 7 × 7 cells.

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from prajna.vision import images, model
path = Path("samples/chest-phantom.png")
_, pixels = images.prepare(path.name, path.read_bytes(), images.CXR)
scores, maps = model.infer(pixels)
print(len(scores), maps.shape)
PY
.venv/bin/python -m streamlit run app.py
```

Model Management checks file presence. At load time, the app verifies hashes and stops inference on a mismatch. Reinstall from the pinned release and restart the process if files are missing or damaged. The running application makes no model download requests. Its local image viewer works without the classifier. Reference indexing and search require MiniLM.

## Supported inputs

Use the dedicated Vision upload for one still image up to 16 MiB, with each side from 32 to 8,192 pixels and at most 16,000,000 total pixels. Existing project PNG and JPEG files can also be opened from **Workspaces**. The separate project importer retains its 5 MiB limit. The app checks the actual format against the filename and rejects invalid or animated images.

| User-selected modality | PNG or JPEG | Accepted DICOM modality codes | Analysis |
| --- | --- | --- | --- |
| Chest X-ray | Yes | DX, CR | Experimental scores and activation maps for frontal PA or AP images only |
| CT | Yes | CT | Single-image viewing, preprocessing and basic quality statistics |
| MRI | Yes | MR | Single-image viewing, preprocessing and basic quality statistics |
| Ultrasound | Yes | US | Single-image viewing, preprocessing and basic quality statistics |
| Histopathology | Yes | SM, GM | Single-image viewing, preprocessing and basic quality statistics |

There is no automatic modality detection. Confirm the modality and view before submitting. For chest DICOM, supplied body part and projection tags must agree with supported chest and frontal views. Missing tags cannot establish that the selection is correct. A mislabeled raster can still yield meaningless scores.

The bundled phantom uses the chest workflow for demonstration. Earlier versions showed the selected modality as the source in JSON and left the demo overlay unlabelled. Vision now identifies the fixture by its exact dimensions and decoded grayscale pixel hash, even after a rename or lossless re-encoding. The viewer, score panel, activation panel and exports identify it as synthetic. Resizing, lossy compression or other pixel changes can prevent recognition. This check cannot identify arbitrary synthetic images.

### DICOM limits

The reader supports a subset of Part 10 `.dcm` and `.dicom` files. It accepts single-frame, uncompressed explicit or implicit little-endian MONOCHROME1 or MONOCHROME2 images with 8 or 16 allocated bits. It checks bit fields, dimensions and payload size, applies rescale slope/intercept and the first linear window if supplied, otherwise scales the intensity range, and inverts MONOCHROME1 for display. Only technical fields such as modality, bit depth, polarity, window method and chest view are shown.

Compressed files, multiple frames, colour DICOM, nonlinear windows, lookup tables and images declared for processing are unsupported. There is no series reconstruction, cine playback, whole-slide tiling, diagnostic display calibration or PACS integration. A preview cannot substitute for the original study.

## Preprocessing and quality

`prajna/vision/images.py` decodes a copy in memory. Raster previews account for EXIF orientation, convert transparency against black and scale 16-bit grayscale PNGs to 8 bits. The original preview is a display copy at most 1,024 pixels on the long side. Contrast enhancement stretches the grayscale preview after a 1% cutoff at each end. The model uses the unenhanced grayscale centre square resampled to 224 × 224 by Pillow bilinear interpolation, then scaled from [0, 255] to [−1024, 1024]. Cropping can discard relevant anatomy. The display conversion and interpolation can differ from upstream training pipelines.

Quality checks describe the crop. Warnings flag a short side below 224 pixels, cropped chest margins, mean outside 35–220 or standard deviation below 25 on an 8-bit scale. Standard deviation below 2 disables scoring. These are engineering heuristics and cannot assess positioning, pathology, exposure adequacy or clinical quality.

## Model and explanation

Vision uses the [TorchXRayVision DenseNet-121 mixed-dataset release](https://arxiv.org/abs/2002.02497). Upstream lists NIH ChestX-ray14, PadChest, CheXpert, MIMIC-CXR, Google-labeled NIH data, OpenI and RSNA. This 224-pixel single-channel model provides 18 outputs and a linear classification head after global average pooling. It was chosen over a larger 512-pixel network to keep CPU inference practical and support direct class activation maps. No additional training was performed.

- `prajna/vision/model.py` reconstructs the network using Torchvision 0.23.0 and PyTorch 2.8.0 in evaluation and inference mode on CPU. The project uses no GPU-specific execution path. Linux x86-64 was tested. Apple Silicon, including M3, has not been tested.
- Each bar displays 100 times the sigmoid of an individual logit. Values need not sum to 100. The app omits TorchXRayVision's optional operating-point remapping. The highest score selects the initial label for inspection. There is no positive threshold, diagnosis, normality determination, confidence interval or calibrated patient risk.
- Training labels, patient populations, site-specific markers, scanner settings, projection and image processing can all affect scores. A low score cannot exclude a finding. No local sensitivity, specificity, accuracy or clinical validation is claimed.
- The class activation map (CAM) sums the final rectified feature channels weighted by the selected class's linear coefficients. Its spatial mean plus that class's bias reproduces the logit. Only positive contributions are shown, scaled to the map's maximum and enlarged from 7 × 7 to the **same crop** used for scoring. Each class has its own colour scale. Spatially flat or nonpositive maps are withheld. Warm areas can highlight borders or artefacts and do not prove a lesion or localise its boundaries.
- `prajna/local_models.py` shares a lock across inference and tokenisation. Switching models clears the previous cached network and collects cyclic references before loading the next one. Reselecting a label uses the session's small activation arrays. Library and image operations may wait for each other. Allocators can retain memory after an object is released.

## Image and reference workflow

Both Clinical and Vision use the same authorised [Knowledge library](clinical.md#knowledge-ingestion-and-persistence). Index a textbook, guideline or research PDF once. Uploading, duplicate detection, optional English OCR, cancellation, extraction, page-bounded chunks, MiniLM embeddings, SQLite persistence, FAISS search and deletion use the existing implementation. Deletion affects both workspaces.

Selecting a score populates an editable text question and updates the activation map. Only the question goes to retrieval. You can also ask independently about signs, appearances, anatomy, terminology, modalities, differentials, clinical correlations or limitations. Coverage depends entirely on the indexed sources. Neither the image nor its scores are used to rank documents.

Vision displays up to three short excerpts, each at most 420 characters from the extracted page text. It reports title, available chapter or section, physical PDF page, OCR status where relevant and cosine similarity. Missing heading labels are identified. Page 1 includes any cover. OCR and reading order can distort the source. Check the original page. When evidence is insufficient, related passages may still be displayed for review. A citation cannot independently verify anything visible in an image. There is no generative interpretation, diagnosis or treatment recommendation.

## Data handling and exports

Keep Streamlit on a trusted local machine. In cloud workspaces the browser sends uploads to the cloud computer running Streamlit. Use only synthetic inputs there. No external imaging service receives data. Use only authorised, identifier-free materials. The DICOM reader rejects a populated patient name, ID, birth date or address. A supplied `BurnedInAnnotation` must decode to a single `NO`. The previous check missed padded or conflicting affirmative values. A missing flag is allowed and gives no assurance about pixel content. These checks cannot reliably detect identifiers in pixels, filenames, unexamined tags or free text. Vision provides no de-identification guarantee.

Temporary uploads are not written to the project database. Previews and temporary data can remain in browser or server session memory. A new preparation replaces the previous session crop and maps. Opening an existing project image leaves its original bytes intact. Project files and indexed reference text remain unencrypted in SQLite.

**Vision JSON** contains the image digest, dimensions, limited technical metadata, quality measurements, model version and scores when run, and the current search question and citation data when available. It excludes image bytes. **Overlay PNG** contains the image crop and can show identifiers in the pixels. Keep exports private. Follow document permissions for all excerpts.

For the bundled sample, JSON marks `source.syntheticPhantom` as true, sets `source.modality` to “Synthetic phantom” and records the selected workflow separately. The sample overlay download adds a labelled 24-pixel footer below the 224 × 224 overlay. The model input and preview remain unchanged. Other overlay downloads stay 224 × 224.

## Verification

Install the [development dependencies and Chromium](../README.md#development-and-checks) and both sets of weights before the integration tests. English Tesseract is required to run the OCR test without a skip.

```sh
.venv/bin/python -m pytest -q tests/test_vision.py
.venv/bin/python -m pytest -q tests/test_browser.py -k vision
.venv/bin/python -m pytest -q
```

The software checks use synthetic fixtures. An independent comparison loaded the pinned original checkpoint with TorchXRayVision 1.5.7 and the converted file with PRAJÑA. All 727 state tensors and the ordering of all 18 labels matched, allowing for spacing and capitalisation. The comparison used the phantom crop, NumPy random bytes from seed 912 and a horizontal grayscale ramp, each 224 × 224 with identical input scaling.

On the tested Linux CPU, the maximum absolute difference across 54 raw sigmoid comparisons was **0.0**. The upstream pretrained model applies operating-point normalisation by default. Applying its `op_norm` to PRAJÑA scores for comparison also reproduced the upstream default outputs with maximum absolute difference **0.0**. The UI displays the uncalibrated sigmoid scores before that remapping. This verifies conversion on those inputs only.

### Milestone 4 Linux results

The quality gate used a fresh Linux x86-64 environment with Python 3.11.18, pytest 9.2.0 and CPU PyTorch 2.8.0. A clean archive of GitHub main at `05e1006d5abad1871242048d57eb679aa0715640` passed all **190 original tests** in 112.81 seconds. The final run retained every original test ID and added two ambiguous DICOM flag cases and one upload safety test. **193 passed, 0 failed, 0 skipped** in 114.19 seconds.

| Module | Tests passed |
| --- | ---: |
| Vision | 40 |
| Knowledge | 25 |
| Clinical | 22 |
| Privacy | 61 |
| Storage and validation | 27 |
| Chromium integration across all workspaces | 18 |

The Chromium tests verified phantom labelling, uncalibrated scores, activation maps, the page 2 reference and its context warning, JSON and PNG exports, an unsupported question and viewer-only restrictions for CT, MRI, ultrasound and histopathology. Layout checks used 1440, 820 and 390 pixel widths. An additional browser check outside the suite verified rejection of a synthetic DICOM containing a patient name, technical metadata in JSON and a clean PNG metadata dictionary. All six sample files retained their original hashes.

The browser tests observed no console errors or off-host HTTP or WebSocket requests. A Python audit hook blocked nonlocal socket connections and DNS lookups during the suite and recorded no external attempts. This covers the exercised paths after installing the weights. Physical mobile devices and Apple M3 were not tested.

In a separate single-process CPU check, four rounds of MiniLM encoding followed by DenseNet inference released the previous network on all seven switches, verified by weak references. Peak observed resident memory was 661.6 MiB including the Python runtime and libraries. The crop and activation arrays used 53,704 bytes together. That measurement excludes the browser, Streamlit session overhead and concurrent users. Opening a different page alone does not evict a model. Loading the next network triggers eviction.
