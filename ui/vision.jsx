import { useRef, useState } from "preact/hooks";
import {
  ScanLine,
  Image as Picture,
  Download,
  Scan,
  Activity,
  SlidersHorizontal,
  Layers,
  ArrowRight,
} from "lucide-preact";
import { Transfer } from "./refinery";
import Knowledge from "./knowledge";

const warning =
  "Experimental research only. Scores are not diagnoses or calibrated clinical probabilities. A radiologist must interpret the original image.";
const demoNotice =
  "Synthetic phantom. Demonstration only. The image and scores have no clinical meaning.";
function download(report) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  a.download = "prajna-vision.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

function Upload({ data, selected, send, resetError, clear, prepared }) {
  const projectImages = data.datasets.filter((d) =>
    ["PNG", "JPEG", "JPG"].includes(d.kind),
  );
  const [source, setSource] = useState(selected || "");
  const [file, setFile] = useState(null);
  const [mode, setMode] = useState("");
  const [allowed, confirm] = useState(false);
  const [reading, read] = useState(false);
  const [problem, warn] = useState("");
  const picker = useRef();
  function reset() {
    confirm(false);
    warn("");
    resetError();
    clear();
  }
  function choose(f) {
    if (!f || reading) return;
    reset();
    setSource("");
    setFile(null);
    if (
      !/\.(png|jpe?g|dcm|dicom)$/i.test(f.name) ||
      !f.size ||
      f.size > 16 * 1024 ** 2
    ) {
      warn("Choose one PNG, JPEG or DICOM image up to 16 MiB.");
      return;
    }
    setFile(f);
  }
  function submit(e) {
    e.preventDefault();
    clear();
    warn("");
    const cmd = {
      action: "visionPrepare",
      modality: mode,
      authorised: allowed,
    };
    if (source) {
      send({ ...cmd, id: source }, prepared);
      return;
    }
    const reader = new FileReader();
    read(true);
    reader.onerror = () => {
      read(false);
      warn("Unable to read this file.");
    };
    reader.onload = () => {
      read(false);
      send(
        { ...cmd, file: file.name, content: reader.result.split(",")[1] },
        prepared,
      );
    };
    reader.readAsDataURL(file);
  }
  return (
    <section class="panel">
      <h3>
        <ScanLine />
        Image upload centre
      </h3>
      <form class="padded v-upload" onSubmit={submit}>
        {projectImages.length > 0 && (
          <select
            disabled={reading}
            aria-label="Image source"
            value={source}
            onChange={(e) => {
              reset();
              setSource(e.target.value);
              setFile(null);
            }}
          >
            <option value="">Temporary upload</option>
            {projectImages.map((f) => (
              <option value={f.id}>
                {data.projects.find((p) => p.id === f.project)?.name} / {f.name}
              </option>
            ))}
          </select>
        )}
        {!source && (
          <>
            <input
              hidden
              type="file"
              ref={picker}
              aria-label="Medical image"
              accept=".png,.jpg,.jpeg,.dcm,.dicom"
              onChange={(e) => {
                choose(e.target.files[0]);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              disabled={reading}
              class="drop"
              onClick={() => picker.current.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                choose(e.dataTransfer.files[0]);
              }}
            >
              <Picture size={28} />
              <strong>{file?.name || "Choose or drop an image"}</strong>PNG ·
              JPEG · DICOM · 16 MiB
            </button>
          </>
        )}
        <label>
          Modality
          <select
            aria-label="Modality"
            required
            value={mode}
            disabled={reading}
            onChange={(e) => {
              reset();
              setMode(e.target.value);
            }}
          >
            <option value="">Select image workflow</option>
            {data.vision.modalities.map((m) => (
              <option value={m}>
                {m}
                {m === "Chest X-ray"
                  ? " · PA / AP or phantom demo"
                  : " · Viewer only"}
              </option>
            ))}
          </select>
        </label>
        <label class="check">
          <input
            disabled={reading}
            type="checkbox"
            checked={allowed}
            required
            onChange={(e) => {
              confirm(e.target.checked);
              if (!e.target.checked) clear();
            }}
          />
          I have permission to use this identifier-free image and have verified
          the modality and view or selected the synthetic demo.
        </label>
        {problem && <div role="alert">{problem}</div>}
        <button
          class="primary"
          disabled={reading || !mode || (!source && !file) || !allowed}
        >
          {reading ? "Reading…" : "Prepare image"}
          <ArrowRight />
        </button>
        <small>
          Processed on the Streamlit host. In cloud sessions use synthetic
          images only. No automatic de-identification.
        </small>
      </form>
    </section>
  );
}

function Viewer({ image }) {
  const [view, change] = useState("preview");
  return (
    <section class="panel v-viewer">
      <h3>
        <Picture />
        {image?.syntheticPhantom ? "Synthetic phantom" : "Image viewer"}{" "}
        {image && (
          <small>
            {image.format} · {image.width} × {image.height}
          </small>
        )}
      </h3>
      {image ? (
        <>
          <div class="v-canvas">
            <img
              src={image[view]}
              alt={
                {
                  preview: "Original preview",
                  enhanced: "Enhanced grayscale",
                  crop: "Centre crop",
                }[view]
              }
            />
          </div>
          <div class="v-tabs">
            {[
              ["preview", "Original preview"],
              ["enhanced", "Contrast"],
              ["crop", "224 × 224 crop"],
            ].map(([k, t]) => (
              <button aria-pressed={view === k} onClick={() => change(k)}>
                {t}
              </button>
            ))}
          </div>
          <div class="caption">
            <strong>
              <SlidersHorizontal size={15} /> Preprocessing workspace
            </strong>
            <p>
              Centre crop · Grayscale mean {image.mean} / 255 · Contrast SD{" "}
              {image.contrast}
            </p>
            {image.format === "DICOM" && (
              <p>
                {Object.entries(image.metadata)
                  .map(([k, v]) => k + " " + v)
                  .join(" · ")}
              </p>
            )}
            Contrast stretches the grayscale preview only. The chest model uses
            the unenhanced crop scaled to −1024…1024.
            {image.warnings.map((t) => (
              <div class="gold">{t}</div>
            ))}
          </div>
        </>
      ) : (
        <div class="v-blank">
          <Scan size={48} strokeWidth={1} />
          <strong>Awaiting image</strong>
          <span>Prepare an image to review its pixels, contrast and crop.</span>
        </div>
      )}
    </section>
  );
}

function Analysis({ image, model, analysis, run, choose }) {
  const rows = analysis
    ? Object.entries(analysis.scores).sort((a, b) => b[1] - a[1])
    : [];
  return (
    <section class="panel">
      <h3>
        <Activity />
        AI analysis <small>Experimental</small>
      </h3>
      <div class="padded">
        <strong>
          DenseNet-121 ·{" "}
          {image?.syntheticPhantom
            ? "Synthetic phantom demo"
            : "Frontal chest X-ray"}
        </strong>
        <p>
          {model.name} · {model.release} · CPU
        </p>
        {!model.installed && (
          <div class="caution">
            Local weights missing. Run python -m prajna.vision.install before
            offline use.
          </div>
        )}
        {image && !image.eligible && (
          <p class="gold">
            {image.workflow !== "Chest X-ray"
              ? "Viewer only. No classifier for this modality."
              : "Input unsuitable for analysis."}
          </p>
        )}
        {!analysis ? (
          <button
            class="primary"
            disabled={!image?.eligible || !model.installed}
            onClick={run}
          >
            Run chest analysis <ArrowRight />
          </button>
        ) : (
          <>
            <small>
              Uncalibrated research scores. Independent sigmoid outputs with no
              positive cutoff. Select a label to inspect its activation and fill
              the reference question.
            </small>
            <div class="v-scores">
              {rows.map(([name, n]) => (
                <button
                  aria-pressed={analysis.finding === name}
                  onClick={() => choose(name)}
                >
                  <span>{name}</span>
                  <span class="v-bar">
                    <i style={{ width: n * 100 + "%" }} />
                  </span>
                  <span>{(100 * n).toFixed(2)}%</span>
                </button>
              ))}
            </div>
          </>
        )}
        <details>
          <summary>Model details and limitations</summary>
          <small>
            Trained on mixed public and controlled-access chest datasets
            including NIH, PadChest, CheXpert and MIMIC-CXR. Labels, equipment,
            view and population can bias scores. No clinical validation here.
            Expected SHA-256 · {model.sha256}
          </small>
        </details>
      </div>
    </section>
  );
}

function Maps({ image, analysis }) {
  const map = analysis.map;
  return (
    <section class="panel">
      <h3>
        <Layers />
        Explainability viewer
      </h3>
      <div class="padded">
        <strong>
          {image.syntheticPhantom && "Synthetic phantom · "}
          {analysis.finding} · Class activation map
        </strong>
        {map.heatmap ? (
          <>
            <div class="v-maps">
              {[
                [image.crop, "Input crop"],
                [map.heatmap, "Heatmap"],
                [map.overlay, "Overlay"],
              ].map(([src, name]) => (
                <figure>
                  <img src={src} alt={name} />
                  <figcaption>{name}</figcaption>
                </figure>
              ))}
            </div>
            <div class="v-key">
              Low <i /> High activation
            </div>
          </>
        ) : (
          <p>No spatially varying positive activation for this label.</p>
        )}
        <small>
          Warm colours show relative positive model activation on the 224 × 224
          crop. The map is enlarged from 7 × 7 cells. It is not proof of
          pathology or a lesion boundary.
        </small>
      </div>
    </section>
  );
}

export default function Vision(props) {
  const { data, send, error } = props;
  const [image, setImage] = useState(null);
  const notice = image?.syntheticPhantom ? demoNotice : warning;
  const [analysis, result] = useState(null);
  const [suggestion, suggest] = useState(null);
  const [evidence, cite] = useState(null);
  function clear() {
    setImage(null);
    result(null);
    suggest(null);
    cite(null);
  }
  function select(next) {
    result(next);
    cite(null);
    suggest({ text: "What is " + next.finding.toLowerCase() + "?" });
  }
  function run() {
    send({ action: "visionRun", key: image.key }, select);
  }
  function choose(finding) {
    send({ action: "visionMap", key: image.key, finding }, (map) =>
      select({ ...analysis, finding, map }),
    );
  }
  function report() {
    const {
      format,
      modality,
      width,
      height,
      metadata,
      digest,
      mean,
      contrast,
      warnings,
    } = image;
    download({
      notice,
      source: {
        format,
        modality,
        syntheticPhantom: image.syntheticPhantom,
        workflow: image.workflow,
        width,
        height,
        metadata,
        sha256: digest,
      },
      quality: { mean, contrast, warnings },
      analysis: analysis
        ? {
            model: analysis.model,
            scores: analysis.scores,
            selected: analysis.finding,
            input: "Grayscale central square, 224 x 224, [-1024, 1024]",
          }
        : null,
      backgroundOnly: "Reference passages do not confirm any image finding.",
      references: evidence,
    });
  }
  return (
    <div class="clinical vision">
      <div class="between">
        <div>
          <div class="kicker">PRAJÑA Vision</div>
          <h1>Multimodal Vision</h1>
        </div>
        <span class="clinical-state">
          <i />
          Local processing · CPU
        </span>
      </div>
      <div class="caution">{notice}</div>
      {error && (
        <div class="caution v-error" role="alert">
          {error}
        </div>
      )}
      <div class="v-grid">
        <Upload {...props} clear={clear} prepared={setImage} />
        <Viewer key={image?.key || "empty"} image={image} />
      </div>
      <div class="v-grid v-review">
        <div class="v-stack">
          <Analysis {...{ image, analysis, run, choose }} model={data.vision} />
          {analysis && <Maps {...{ image, analysis }} />}
          <section class="panel">
            <h3>
              <Download />
              Export centre
            </h3>
            <div class="padded">
              <small>
                Research JSON includes selected citations and short excerpts
                when available. Keep exports private and respect document
                permissions.
              </small>
              <div class="v-download">
                <button class="secondary" disabled={!image} onClick={report}>
                  Vision JSON
                </button>
                {analysis?.map.overlay && (
                  <a
                    class="secondary"
                    href={analysis.map.download || analysis.map.overlay}
                    download={
                      image.syntheticPhantom
                        ? "synthetic-phantom-activation.png"
                        : "experimental-activation-overlay.png"
                    }
                  >
                    Overlay PNG
                  </a>
                )}
              </div>
              {analysis && <Transfer {...props} visionKey={image.key} />}
            </div>
          </section>
        </div>
        <Knowledge
          key={image?.key || "library"}
          {...props}
          radiology
          suggestion={suggestion}
          onResult={cite}
        />
      </div>
    </div>
  );
}
