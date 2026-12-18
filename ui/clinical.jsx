import { useEffect, useRef, useState } from "preact/hooks";
import {
  Activity,
  BookOpen,
  ClipboardList,
  FileText,
  Download,
  Plus,
  Save,
  ScanText,
  Trash2,
  Upload,
  ArrowRight,
} from "lucide-preact";
import { Empty } from "./dashboard";
import Knowledge from "./knowledge";
import Understand from "./understand";
import { Layers } from "lucide-preact";

function download(result) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          {
            source: "Local rule extraction",
            reviewed: result.reviewed,
            entities: result.entities,
            links: result.links,
          },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
  );
  a.download = "prajna-clinical.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

function Summary({ result, assertions }) {
  if (!result)
    return (
      <Empty icon={Activity} title="No extraction yet">
        Enter a synthetic note to see its findings here.
      </Empty>
    );
  return (
    <div class="findings">
      {assertions.map((status) => (
        <div>
          <span class={"assertion " + status}>{status}</span>
          <div>
            {Array.from(
              new Set(
                result.entities
                  .filter((e) => e.assertion === status)
                  .map((e) => e.value),
              ),
            ).join(", ") || "Not stated"}
          </div>
        </div>
      ))}
      <small>
        {result.saved
          ? "Review saved with the project file."
          : result.reviewed
            ? "Reviewed in this session."
            : "Rule suggestions · Awaiting review."}{" "}
        Mentions only. Check context and who each finding concerns.
      </small>
    </div>
  );
}

function Review({ data, result, rows, edit, apply, dirty, savedFile }) {
  const { categories, assertions } = data.clinical;
  function patch(i, field, value) {
    edit(rows.map((r, j) => (j === i ? { ...r, [field]: value } : r)));
  }
  return (
    <>
      <section class="panel">
        <h3>
          <ScanText />
          Clinical entity extraction <small>{rows.length} mentions</small>
        </h3>
        <div class="caption">
          Review each source phrase. Edit its type or assertion, remove a
          mismatch or select a phrase in the note to add it. Positive means
          mentioned without a detected qualifier.
        </div>
        {rows.length > 0 && (
          <div class="scrolltable">
            <table>
              <thead>
                <tr>
                  <th>Source evidence</th>
                  <th>Category</th>
                  <th>Assertion</th>
                  <th>Context</th>
                  <th>Remove</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr>
                    <td>
                      <strong>{r.value}</strong>
                      <small>{r.evidence}</small>
                    </td>
                    <td>
                      <select
                        aria-label={"Category " + (i + 1)}
                        value={r.category}
                        onChange={(e) => patch(i, "category", e.target.value)}
                      >
                        {categories.map((c) => (
                          <option>{c}</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <select
                        aria-label={"Assertion " + (i + 1)}
                        value={r.assertion}
                        onChange={(e) => patch(i, "assertion", e.target.value)}
                      >
                        {assertions.map((c) => (
                          <option>{c}</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      {[r.severity, r.time].filter(Boolean).join(" · ") ||
                        "Not stated"}
                    </td>
                    <td>
                      <button
                        class="icon danger"
                        aria-label={"Remove mention " + (i + 1)}
                        onClick={() => edit(rows.filter((_, j) => j !== i))}
                      >
                        <Trash2 />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div class="review-actions">
          <button
            class="secondary"
            disabled={dirty}
            onClick={() => download(result)}
          >
            <Download />
            Clinical JSON
          </button>
          <button class="primary" onClick={apply}>
            <Save />
            {savedFile ? "Save review" : "Apply review"}
          </button>
        </div>
      </section>
      {!dirty && (
        <section class="panel">
          <h3>
            <Activity />
            Relationships in the text
          </h3>
          {!result.links.length ? (
            <div class="caption">No supported relationship pattern found.</div>
          ) : (
            result.links.map((l) => (
              <div class="row">
                <div>
                  <strong>{l.evidence}</strong>
                  <small>
                    {l.label} · {rows[l.from].assertion} →{" "}
                    {rows[l.to].assertion}
                  </small>
                </div>
              </div>
            ))
          )}
          <div class="caption">
            Links reflect wording between adjacent mentions. They do not
            establish causation, treatment effectiveness or diagnosis.
          </div>
        </section>
      )}
    </>
  );
}

function Notes({ data, selected, send, resetError, go }) {
  const files = data.datasets.filter((d) => d.kind === "TXT");
  const [key, setKey] = useState(
    files.some((d) => d.id === selected) ? selected : "",
  );
  const [text, write] = useState("");
  const [result, receive] = useState(null);
  const [rows, setRows] = useState([]);
  const [dirty, mark] = useState(false);
  const [problem, warn] = useState("");
  const area = useRef(),
    picker = useRef();
  function reset(value) {
    write(value);
    receive(null);
    mark(false);
    setRows([]);
    warn("");
    resetError();
  }
  function useResult(value) {
    write(value.text);
    receive(value);
    setRows(value.entities);
    mark(false);
    warn("");
  }
  function analyse() {
    send(
      { action: "analyseNote", id: key || null, text: key ? undefined : text },
      useResult,
    );
  }
  useEffect(() => {
    if (key) analyse();
  }, [key]);
  function edit(next) {
    setRows(next);
    mark(true);
    warn("");
    resetError();
  }
  function add() {
    const target = area.current;
    const start = Array.from(text.slice(0, target.selectionStart)).length;
    const end = Array.from(text.slice(0, target.selectionEnd)).length;
    const value = Array.from(text).slice(start, end).join("");
    if (
      !value.trim() ||
      end - start > 160 ||
      rows.some((r) => start < r.end && end > r.start)
    )
      return warn(
        "Select a new, non-overlapping source phrase of up to 160 characters.",
      );
    edit(
      [
        ...rows,
        {
          start,
          end,
          value,
          evidence: value,
          category: "Symptom",
          assertion: "Uncertain",
        },
      ].sort((a, b) => a.start - b.start),
    );
  }
  async function load(file) {
    if (!file) return;
    if (!/\.txt$/i.test(file.name) || !file.size || file.size > 200000)
      return warn("Choose a UTF-8 TXT file up to 50,000 characters.");
    try {
      const value = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      if (!value.trim() || value.length > 50000) throw Error();
      setKey("");
      reset(value.replace(/\r\n?/g, "\n"));
    } catch {
      warn("Choose a non-empty UTF-8 note of up to 50,000 characters.");
    }
  }
  return (
    <>
      <div class="note-grid">
        <section class="panel">
          <h3>
            <FileText />
            Clinical text workspace
            <button class="link" onClick={() => picker.current.click()}>
              <Upload />
              Load TXT
            </button>
          </h3>
          <input
            hidden
            type="file"
            accept=".txt"
            ref={picker}
            onChange={(e) => {
              load(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <div class="padded">
            <select
              aria-label="Clinical note source"
              value={key}
              onChange={(e) => {
                reset("");
                setKey(e.target.value);
              }}
            >
              <option value="">Temporary note</option>
              {files.map((f) => (
                <option value={f.id}>
                  {data.projects.find((p) => p.id === f.project)?.name} /{" "}
                  {f.name}
                </option>
              ))}
            </select>
            <textarea
              ref={area}
              aria-label="Clinical note"
              readOnly={!!key}
              spellcheck={false}
              value={text}
              maxLength={50000}
              placeholder="Paste a synthetic note here or load a text file…"
              onInput={(e) => reset(e.target.value)}
            />
            <div class="between">
              {result ? (
                <button class="link" onClick={add}>
                  <Plus />
                  Add selected phrase
                </button>
              ) : (
                <small>{text.length.toLocaleString()} / 50,000</small>
              )}
              {!key && (
                <button
                  class="primary"
                  disabled={!text.trim() || !!result}
                  onClick={analyse}
                >
                  Extract entities <ArrowRight size={15} />
                </button>
              )}
            </div>
            {problem && <p role="alert">{problem}</p>}
            <div class="note-help">
              {key
                ? "Source read-only. Saving updates the attached review."
                : "Temporary notes and reviews clear on navigation. For a saved review, "}{" "}
              {!key && (
                <button class="link" onClick={() => go("Data Import")}>
                  import TXT into a project
                </button>
              )}
            </div>
          </div>
        </section>
        <section class="panel">
          <h3>
            <ClipboardList />
            Clinical summary
          </h3>
          {dirty ? (
            <div class="caption">
              Apply your edits to refresh the summary and links.
            </div>
          ) : (
            <Summary result={result} assertions={data.clinical.assertions} />
          )}
        </section>
      </div>
      {result && (
        <Review
          {...{ data, result, rows, edit, dirty, savedFile: key }}
          apply={() =>
            send(
              {
                action: "saveReview",
                id: key || null,
                text: key ? undefined : text,
                annotations: rows.map(
                  ({ start, end, category, assertion }) => ({
                    start,
                    end,
                    category,
                    assertion,
                  }),
                ),
              },
              useResult,
            )
          }
        />
      )}
    </>
  );
}
export default function Clinical(props) {
  const { data, resetError, error, selected } = props;
  const [active, tab] = useState(selected === "library" ? 1 : 0);
  const library = active === 1;
  return (
    <div class="clinical">
      <div class="between">
        <div>
          <div class="kicker">PRAJÑA Clinical</div>
          <h1>Clinical Intelligence</h1>
        </div>
        <span class="clinical-state">
          <i />
          {active
            ? data.clinical.model
              ? "Local MiniLM · CPU"
              : "Model missing"
            : "Local English rules"}
        </span>
      </div>
      <div class="clinical-tabs">
        {["Clinical notes", "PRAJÑA Knowledge", "PRAJÑA Understand"].map(
          (name, i) => (
            <button
              aria-current={active === i ? "page" : undefined}
              onClick={() => {
                resetError();
                tab(i);
              }}
            >
              {i === 2 ? <Layers /> : i ? <BookOpen /> : <Activity />}
              {name}
            </button>
          ),
        )}
      </div>
      <div class="clinical-info">
        {active === 2
          ? "Review source cases, search by phenotype and follow confirmed links to figures. Research use only."
          : library
            ? "Find cited passages in authorised textbooks, guidelines and research papers."
            : "Extract and review documented mentions. No generated interpretations, diagnoses or treatment advice."}
      </div>
      {error && (
        <div role="alert" class="caution">
          {error}
        </div>
      )}
      <div hidden={active !== 0} class="clinical-stack">
        <Notes {...props} />
      </div>
      <div hidden={!library}>
        <Knowledge {...props} />
      </div>
      <div hidden={active !== 2}>
        <Understand {...props} Review={Review} />
      </div>
    </div>
  );
}
