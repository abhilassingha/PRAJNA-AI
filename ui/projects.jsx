import { useState, useRef } from "preact/hooks";
import {
  Plus,
  Folder,
  File,
  Upload,
  FileUp,
  Trash2,
  ArrowLeft,
  Download,
  X,
  CheckCircle2,
} from "lucide-preact";
import { Empty, ProjectRow, bytes, date } from "./dashboard";

export function NameInput() {
  return (
    <label>
      Project name
      <input
        name="name"
        required
        maxLength={80}
        placeholder="e.g. Imaging study"
        autocomplete="off"
      />
    </label>
  );
}

export function Projects({ data, selected, go, create, remove }) {
  const project = data.projects.find((p) => p.id === selected);
  const files = data.datasets.filter((d) => d.project === selected);
  if (!project)
    return (
      <>
        <div class="between">
          <h1>Workspaces</h1>
          <button class="primary" onClick={create}>
            <Plus />
            New project
          </button>
        </div>
        <p>Organise local datasets by project. Use synthetic data only.</p>
        <section class="panel">
          <h3>
            <Folder />
            Projects ({data.projects.length})
          </h3>
          {data.projects.length ? (
            data.projects.map((project) => (
              <ProjectRow {...{ project, go, datasets: data.datasets }} />
            ))
          ) : (
            <Empty icon={Folder} title="No projects yet">
              <button class="link" onClick={create}>
                Create your first project
              </button>
            </Empty>
          )}
        </section>
      </>
    );
  return (
    <>
      <button class="link back" onClick={() => go("Workspaces")}>
        <ArrowLeft />
        All projects
      </button>
      <div class="between">
        <h1>{project.name}</h1>
        <button class="primary" onClick={() => go("Data Import", selected)}>
          <Upload />
          Import data
        </button>
      </div>
      <p>
        Created {date(project.created)} ·{" "}
        {bytes(files.reduce((s, f) => s + f.size, 0))} stored ·{" "}
        {data.runs.filter((r) => files.some((f) => f.id === r.dataset)).length}{" "}
        privacy assessments
      </p>
      <section class="panel">
        <h3>
          <File />
          Datasets ({files.length})
        </h3>
        {files.length ? (
          files.map((f) => (
            <div class="row">
              <File class="gold" />
              <div>
                <strong>{f.name}</strong>
                <small>
                  {f.kind} · {bytes(f.size)} ·{" "}
                  {Object.entries(f.info)
                    .map(([k, v]) => v + " " + k)
                    .join(" · ")}{" "}
                  · {date(f.created)}
                </small>
              </div>
              {["CSV", "JSON"].includes(f.kind) && (
                <button class="link" onClick={() => go("Privacy Engine", f.id)}>
                  Open privacy
                </button>
              )}
              {["CSV", "JSON"].includes(f.kind) && (
                <button
                  class="link ref-open"
                  onClick={() => go("Data Refinery", f.id)}
                >
                  Open refinery
                </button>
              )}
              {["PNG", "JPG", "JPEG"].includes(f.kind) && (
                <button
                  class="link"
                  onClick={() => go("Multimodal Vision", f.id)}
                >
                  Open vision
                </button>
              )}
              {f.kind === "TXT" && (
                <button
                  class="link"
                  onClick={() => go("Clinical Intelligence", f.id)}
                >
                  Open clinical
                </button>
              )}
              <span class="green validated">
                <CheckCircle2 size={15} />
                Validated
              </span>
              <button
                class="icon danger"
                aria-label={"Delete " + f.name}
                onClick={() => remove(f, "deleteFile")}
              >
                <Trash2 />
              </button>
            </div>
          ))
        ) : (
          <Empty icon={File} title="No datasets yet">
            Import a file to add it to this project.
          </Empty>
        )}
      </section>
      <button
        class="secondary danger space"
        onClick={() => remove(project, "deleteProject")}
      >
        <Trash2 />
        Delete project
      </button>
    </>
  );
}

export function Import({ data, selected, send, busy, error, resetError }) {
  const [target, setTarget] = useState(selected ?? data.projects[0]?.id ?? "");
  const [file, setFile] = useState(null);
  const [problem, setProblem] = useState("");
  const [reading, setReading] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef();
  function choose(list) {
    resetError();
    const files = Array.from(list);
    const first = files[0];
    input.current.value = "";
    setFile(null);
    if (files.length !== 1) return setProblem("Choose one file at a time.");
    if (!/\.(csv|json|txt|png|jpe?g)$/i.test(first.name))
      return setProblem("Unsupported file type.");
    if (!first.size || first.size > 5242880)
      return setProblem("Choose a non-empty file up to 5 MB.");
    setProblem("");
    setFile(first);
  }
  function submit(e) {
    e.preventDefault();
    if (!file || busy || reading) return;
    const name = e.currentTarget.elements.namedItem("name")?.value;
    const reader = new FileReader();
    setReading(true);
    reader.onerror = () => {
      setReading(false);
      setProblem("Could not read this file. Select it again.");
    };
    reader.onload = () => {
      setReading(false);
      send({
        action: "upload",
        id: target || null,
        name,
        file: file.name,
        content: reader.result.split(",")[1],
      });
    };
    reader.readAsDataURL(file);
  }
  return (
    <>
      <h1>Data Import</h1>
      <p>
        Validate and store one file at a time. Importing does not run analysis.
      </p>
      <div class="split">
        <form class="panel padded" onSubmit={submit}>
          <label>
            Destination project
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              {data.projects.map((p) => (
                <option value={p.id}>{p.name}</option>
              ))}
              <option value="">+ Create a new project</option>
            </select>
          </label>
          {!target && <NameInput />}
          <input
            hidden
            ref={input}
            type="file"
            accept=".csv,.json,.txt,.jpg,.jpeg,.png"
            onChange={(e) => choose(e.target.files)}
          />
          <button
            type="button"
            class={"drop " + (drag ? "drag" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              choose(e.dataTransfer.files);
            }}
            onClick={() => input.current.click()}
          >
            <FileUp size={32} />
            <strong>{file ? file.name : "Drop a file here or browse"}</strong>
            {file
              ? bytes(file.size) + " · Click to replace"
              : "CSV, JSON, TXT, PNG or JPEG · Up to 5 MB"}
          </button>
          {file && (
            <button
              class="link back"
              type="button"
              onClick={() => {
                setFile(null);
                resetError();
              }}
            >
              <X />
              Clear selection
            </button>
          )}
          {(problem || error) && <p role="alert">{problem || error}</p>}
          <button class="primary" disabled={!file || busy || reading}>
            <Upload />
            {reading ? "Reading…" : busy ? "Validating…" : "Import dataset"}
          </button>
        </form>
        <aside class="panel padded">
          <h3>Import guidelines</h3>
          <p>
            Use synthetic files only. Originals, including metadata, are stored
            unencrypted on the Streamlit host and shared by all users of this
            instance.
          </p>
          <p>
            Use UTF-8 text, CSV with a header or flat JSON records. Tables
            support up to 50,000 rows and 256 columns. Still images can be up to
            16 MP.
          </p>
          <a
            class="link"
            href={
              "data:text/csv;charset=utf-8," + encodeURIComponent(data.sample)
            }
            download="synthetic.csv"
          >
            <Download />
            Download sample CSV
          </a>
          <div>
            <a
              class="link"
              href={
                "data:text/csv;charset=utf-8," +
                encodeURIComponent(data.privacyDemo)
              }
              download="privacy-demo.csv"
            >
              <Download />
              Download privacy demo CSV
            </a>
          </div>
        </aside>
      </div>
    </>
  );
}
