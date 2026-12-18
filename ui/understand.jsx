import { useState, useRef } from "preact/hooks";
import {
  BookOpen,
  Search,
  ClipboardList,
  Image,
  Link,
  ArrowRight,
  Database,
  Download,
  Upload,
  Plus,
} from "lucide-preact";

const steps = [
  ["READ", BookOpen],
  ["SEARCH", Search],
  ["FORM", ClipboardList],
  ["DESCRIBE", Image],
  ["LINK", Link],
];

function download(record) {
  const a = document.createElement("a");
  a.download = "prajna-questionnaire-draft.json";
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(record.export, null, 2)], {
      type: "application/json",
    }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

function Form({ record }) {
  return (
    <section class="panel">
      <h3>
        <ClipboardList /> Evidence form{" "}
        <button class="link" onClick={() => download(record)}>
          <Download /> FHIR-shaped JSON
        </button>
      </h3>
      <div class="caption">
        Rule suggestions from the narrative. Review every sentence before
        export. “Not stated” means no supported value was extracted. Local
        research draft without FHIR validation.
      </div>
      {Object.entries(record.fields).map(([name, list]) => (
        <div class="u-field">
          <strong>{name === "age" ? "Age (years)" : name}</strong>
          <div>
            {list.length
              ? list.map((r) => (
                  <div>
                    <b>{r.value}</b>
                    <blockquote>{r.evidence}</blockquote>
                    <small>
                      Characters {r.start}–{r.end}
                    </small>
                  </div>
                ))
              : "Not stated"}
          </div>
        </div>
      ))}
    </section>
  );
}

function Find({ request, read, show, linkedOnly, available }) {
  const [query, type] = useState(""),
    [hits, set] = useState(null),
    [linked, filter] = useState(linkedOnly);
  return (
    <section class="panel">
      <h3>
        <Search /> {linkedOnly ? "Search linked cases" : "Phenotype search"}
      </h3>
      {available ? (
        <div class="padded u-stack">
          <form
            class="u-inline"
            onSubmit={(e) => {
              e.preventDefault();
              set(null);
              request({ op: "search", query, linked }, (r) => set(r.hits));
            }}
          >
            <input
              aria-label="Phenotype query"
              placeholder="e.g. wheezing and difficulty breathing"
              maxLength={600}
              value={query}
              onInput={(e) => {
                type(e.target.value);
                set(null);
              }}
            />
            <button class="primary" disabled={!query.trim()}>
              Find passages
            </button>
          </form>
          {!linkedOnly && (
            <label class="check">
              <input
                type="checkbox"
                checked={linked}
                onChange={(e) => {
                  filter(e.target.checked);
                  set(null);
                }}
              />
              Only cases with confirmed figures
            </label>
          )}
          <small>
            MiniLM · FAISS · Up to 10 cases by cosine similarity. Results may
            include negated mentions. Check each passage against its source.
          </small>
          {hits?.length === 0 && (
            <p>No passage met the similarity cutoff in this selection.</p>
          )}
          {hits?.map((hit) => (
            <article class="u-hit">
              <small>
                {hit.article} · {hit.id} · Line {hit.line} · Characters{" "}
                {hit.start}–{hit.end} · Cosine {hit.score}
              </small>
              <blockquote>{hit.passage}</blockquote>
              <div class="u-inline">
                <button class="link" onClick={() => read(hit.id)}>
                  Read case <ArrowRight />
                </button>
                {hit.images.map((id) => (
                  <button class="secondary" onClick={() => show(id)}>
                    View figure #{id}
                  </button>
                ))}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div class="caption">
          {linkedOnly
            ? "No confirmed figure links in this collection."
            : "Import case narratives to enable semantic search."}
        </div>
      )}
    </section>
  );
}

function Preview({ image, read }) {
  if (!image)
    return (
      <div class="caption">
        Choose a figure from the index or open a single WebP file. Use
        authorised, de-identified images only.
      </div>
    );
  return (
    <div class="padded u-stack">
      <img class="u-preview" alt="Selected WebP figure" src={image.preview} />
      <strong>
        WebP · {image.width} × {image.height} pixels
      </strong>
      {image.path && (
        <small>
          {image.archive} / {image.path} · {image.status}
        </small>
      )}
      <div>
        Type · {image.type || "Unknown"}
        <br />
        Subtype · {image.subtype || "Unknown"}
        <br />
        Body region · {image.region || "Unknown"}
      </div>
      {image.caption ? (
        <div>
          <small>Companion caption · {image.reference}</small>
          <blockquote>{image.caption}</blockquote>
          <button class="link" onClick={() => read(image.case_id)}>
            Read linked case · {image.case_id}
            <ArrowRight />
          </button>
        </div>
      ) : (
        <small>No confirmed caption or case link.</small>
      )}
      <small>
        Labels come from confirmed companion records. No pixel classification,
        lesion localisation or diagnosis. Check for identifiers in the pixels.
      </small>
    </div>
  );
}

export default function Understand({ send, data, resetError, Review }) {
  const [source, load] = useState(null),
    [step, tab] = useState("READ"),
    [record, select] = useState(null),
    [rows, edit] = useState([]),
    [image, display] = useState(null),
    [query, filter] = useState(""),
    [warning, warn] = useState("");
  const area = useRef(),
    picker = useRef();
  const report = source?.report;
  const dirty = record && rows !== record.entities;
  function request(cmd, done) {
    warn("");
    send(
      {
        action: "understand",
        mode: source?.mode,
        release: source?.release,
        ...cmd,
      },
      done,
    );
  }
  function open(mode) {
    request({ op: "open", mode }, (r) => {
      load(r);
      filter("");
      select(null);
      display(null);
      tab(r.report.cases ? "READ" : "DESCRIBE");
    });
  }
  function browse(offset) {
    request({ op: "browse", query, offset }, load);
  }
  function receive(r) {
    if (image?.case_id !== r.record.id) display(null);
    select(r.record);
    edit(r.record.entities);
  }
  function read(id) {
    request({ op: "read", id }, (r) => {
      receive(r);
      tab("READ");
    });
  }
  function show(id) {
    display(null);
    request({ op: "image", id }, (r) => {
      display(r.image);
      tab("DESCRIBE");
    });
  }
  function add() {
    const t = area.current;
    const start = Array.from(t.value.slice(0, t.selectionStart)).length,
      end = Array.from(t.value.slice(0, t.selectionEnd)).length;
    const value = Array.from(record.text).slice(start, end).join("");
    if (
      !value.trim() ||
      end - start > 160 ||
      rows.some((r) => start < r.end && end > r.start)
    )
      return warn(
        "Select a new, non-overlapping phrase of up to 160 characters.",
      );
    warn("");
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
  function preview(file) {
    if (!file) return;
    display(null);
    if (!/\.webp$/i.test(file.name) || file.size > 5 * 1024 ** 2)
      return warn("Choose one WebP file up to 5 MiB.");
    const reader = new FileReader();
    reader.onload = () =>
      request({ op: "preview", content: reader.result.split(",")[1] }, (r) =>
        display(r.image),
      );
    reader.onerror = () => warn("Could not read this file.");
    reader.readAsDataURL(file);
  }
  const listing = step === "DESCRIBE" ? source?.images : source?.cases;
  return (
    <div class="understand u-stack">
      <section class="panel u-collection">
        <h3>
          <Database /> Case collection{" "}
          {source && (
            <small>
              {source.mode === "demo"
                ? "Synthetic demo"
                : report.per_folder
                  ? "Local sample"
                  : "Local index"}
            </small>
          )}
        </h3>
        <div class="padded u-stack">
          <div class="u-inline">
            <button
              class="primary"
              disabled={dirty}
              onClick={() => open("local")}
            >
              Open local index
            </button>
            <button
              class="secondary"
              disabled={dirty}
              onClick={() => open("demo")}
            >
              Open synthetic demo
            </button>
            {report && (
              <span>
                {report.images.toLocaleString()} entries ·{" "}
                {report.cases.toLocaleString()} cases ·{" "}
                {report.statuses.linked || 0} confirmed links
              </span>
            )}
          </div>
          {source?.mode === "demo" && (
            <small>
              Synthetic cases and marker illustrations only. No PMC source
              material.
            </small>
          )}
          {source?.mode === "local" && (
            <small>
              {report.companion_sha256 &&
                !report.all_cases_read &&
                "Case sample truncated. Links disabled. "}
              {Object.keys(report.archives).join(" · ")} ·{" "}
              {Object.values(report.archives).every((a) => a.audit_match)
                ? "Matches supplied archive hashes"
                : "Unaudited archive version"}{" "}
              · {report.repeated_payloads} repeated payloads · {report.rejected}{" "}
              rejected · {report.missing_caption} missing captions ·{" "}
              {report.orphans ?? "Unknown"} orphans
            </small>
          )}
          <details>
            <summary>How to index local archives</summary>
            <p>
              From the project folder, run{" "}
              <code>python -m prajna.understand "path/to/folder"</code> in your
              activated environment. The first pass reads two WebPs per folder.
              Add <code>--cases "path/to/cases.jsonl"</code> for authorised
              narratives and mappings. Open the local index when the command
              finishes. See docs/understand.md for the schema and full import.
            </p>
          </details>
        </div>
      </section>
      <div class="u-steps">
        {steps.map(([name, Icon]) => (
          <button
            disabled={dirty && name !== "READ"}
            aria-current={step === name ? "step" : undefined}
            onClick={() => {
              tab(name);
              resetError();
              warn("");
            }}
          >
            <Icon />
            {name}
          </button>
        ))}
      </div>
      {warning && (
        <div role="alert" class="caution">
          {warning}
        </div>
      )}
      {source && step !== "SEARCH" && (
        <section class="panel">
          <div class="padded u-stack u-browse">
            <form
              class="u-inline"
              onSubmit={(e) => {
                e.preventDefault();
                browse(0);
              }}
            >
              <input
                aria-label="Filter collection"
                placeholder="Case ID, article ID or image path"
                value={query}
                maxLength={150}
                onInput={(e) => filter(e.target.value)}
              />
              <button class="secondary">Filter</button>
              {source.offset > 0 && (
                <button
                  class="link"
                  type="button"
                  onClick={() => browse(source.offset - 20)}
                >
                  Previous
                </button>
              )}
              {source.more && (
                <button
                  class="link"
                  type="button"
                  onClick={() => browse(source.offset + 20)}
                >
                  Next 20
                </button>
              )}
            </form>
            {listing.length ? (
              <select
                disabled={dirty}
                aria-label={
                  step === "DESCRIBE" ? "Indexed figure" : "Indexed case"
                }
                value=""
                onChange={(e) => {
                  const id = e.target.value;
                  e.target.value = "";
                  if (id)
                    step === "DESCRIBE"
                      ? show(Number(id))
                      : request({ op: "read", id }, receive);
                }}
              >
                <option value="">
                  {step === "DESCRIBE" ? "Select a figure" : "Select a case"} ·{" "}
                  {source.offset + 1}–{source.offset + listing.length}
                </option>
                {listing.map((i) => (
                  <option disabled={i.width === null} value={i.id}>
                    {i.path
                      ? "#" + i.id + " · " + i.path + " · " + i.status
                      : i.id + " · " + i.article + " · Line " + i.line}
                  </option>
                ))}
              </select>
            ) : (
              <small>
                {report.cases || step === "DESCRIBE"
                  ? "No matches on this page."
                  : "No case narratives supplied. Browse WebPs in DESCRIBE."}
              </small>
            )}
            {record && step !== "DESCRIBE" && (
              <div class="u-inline">
                <strong>
                  {record.id} · {record.article}
                </strong>
                <small>
                  Source line {record.line} ·{" "}
                  {record.reviewed ? "Review saved" : "Rule suggestions"}
                </small>
              </div>
            )}
          </div>
        </section>
      )}
      {step === "DESCRIBE" ? (
        <section class="panel">
          <h3>
            <Image /> Figure viewer{" "}
            <button class="link" onClick={() => picker.current.click()}>
              <Upload /> Open WebP
            </button>
          </h3>
          <input
            hidden
            ref={picker}
            type="file"
            accept=".webp"
            onChange={(e) => {
              preview(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <Preview {...{ image, read }} />
        </section>
      ) : !source ? (
        <div class="caution">
          Open a collection to begin. DESCRIBE can also preview an individual
          WebP.
        </div>
      ) : step === "READ" && record ? (
        <>
          <section class="panel">
            <h3>
              <BookOpen />
              Source narrative
            </h3>
            <div class="padded">
              <textarea
                aria-label="Case narrative"
                ref={area}
                readOnly
                value={record.text}
              />
              <div class="u-inline">
                <button class="secondary" onClick={add}>
                  <Plus />
                  Add selected phrase
                </button>
                {dirty ? (
                  <button class="link" onClick={() => edit(record.entities)}>
                    Discard edits
                  </button>
                ) : (
                  <button class="link" onClick={() => tab("FORM")}>
                    Review form
                    <ArrowRight />
                  </button>
                )}
              </div>
              <div class="note-help">
                Positive means present by wording. Negative means absent.
                Hypothetical marks a condition. Save edits before switching
                workflows.
              </div>
            </div>
          </section>
          <Review
            {...{
              data: {
                ...data,
                clinical: {
                  ...data.clinical,
                  assertions: [...data.clinical.assertions, "Hypothetical"],
                },
              },
              result: record,
              rows,
              edit,
              dirty,
              savedFile: true,
            }}
            apply={() =>
              request(
                {
                  op: "save",
                  id: record.id,
                  edits: rows.map(({ start, end, category, assertion }) => ({
                    start,
                    end,
                    category,
                    assertion,
                  })),
                },
                receive,
              )
            }
          />
        </>
      ) : step === "FORM" && record ? (
        <Form record={record} />
      ) : step === "SEARCH" || step === "LINK" ? (
        <>
          {step === "LINK" && (
            <section class="panel">
              <h3>
                <Link /> Source-confirmed figures
              </h3>
              <div class="caption">
                Links require an explicit companion mapping, matching article
                and figure, a reference in the narrative and a caption. Filename
                matches alone remain unresolved.
              </div>
              {record?.figures.length ? (
                record.figures.map((f) => (
                  <div class="u-field">
                    <strong>{f.reference}</strong>
                    <div>
                      <blockquote>{f.caption}</blockquote>
                      <button class="link" onClick={() => show(f.id)}>
                        View figure #{f.id}
                        <ArrowRight />
                      </button>
                    </div>
                  </div>
                ))
              ) : (
                <div class="caption">
                  {record
                    ? "No confirmed figures for this case."
                    : "Choose a case to inspect its links."}
                </div>
              )}
            </section>
          )}
          <Find
            key={source.release + step}
            {...{ request, read, show }}
            linkedOnly={step === "LINK"}
            available={
              step === "LINK" ? report.statuses.linked : report.passages
            }
          />
        </>
      ) : (
        <div class="caution">
          Select an indexed case to review its source evidence.
        </div>
      )}
    </div>
  );
}
