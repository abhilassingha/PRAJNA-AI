import { useState, useEffect, useRef } from "preact/hooks";
import {
  ShieldCheck,
  Upload,
  Download,
  FileText,
  ArrowRight,
  ArrowLeft,
  SlidersHorizontal,
  Database,
  Eye,
  EyeOff,
  Table2,
  ChartNoAxesColumn,
  CircleAlert,
  Check,
  FileJson,
  FileSpreadsheet,
} from "lucide-preact";
import { Empty, bytes, date } from "./dashboard";

export const num = (n) =>
  n == null ? "—" : n.toLocaleString(undefined, { maximumFractionDigits: 3 });
// Avoid rounding a small shortfall to perfect coverage or a nonzero distance to zero.
export function pct(n) {
  if (n == null) return "—";
  if (n > 0 && n < 0.001) return "<0.1%";
  if (n > 0.999 && n < 1) return ">99.9%";
  return (100 * n).toFixed(1) + "%";
}
export function tv(n) {
  if (n > 0 && n < 0.001) return "<0.001";
  if (n > 0.999 && n < 1) return ">0.999";
  return num(n);
}
const labels = ["Dataset overview", "Configure", "Assessment", "Export centre"];
const methods = {
  Review: ["Remove"],
  Direct: ["Remove"],
  Quasi: ["Keep", "Remove", "Year", "Age band", "Interval", "Prefix"],
  Sensitive: ["Keep", "Remove", "Interval"],
};
const roleLabels = {
  Review: "Needs review",
  Direct: "Direct identifier",
  Quasi: "Quasi-identifier",
  Sensitive: "Sensitive",
};
const datasetLabel = (data, d) =>
  data.projects.find((p) => p.id === d.project)?.name + " / " + d.name;

export function finishDownload(chunks, fmt, base = "prajna-privacy") {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(chunks, {
      type: {
        csv: "text/csv",
        json: "application/json",
        pdf: "application/pdf",
      }[fmt],
    }),
  );
  link.download = base + "." + fmt;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

export function Reports({ data, go }) {
  return (
    <>
      <h1>Reports</h1>
      <p>
        The most recent privacy assessment for each dataset. Open an assessment
        to view results and download its PDF.
      </p>
      <section class="panel">
        <h3>
          <FileText />
          Privacy reports
        </h3>
        {!data.runs.length ? (
          <Empty icon={ShieldCheck} title="No assessments yet">
            <button class="link" onClick={() => go("Privacy Engine")}>
              Open Privacy Engine <ArrowRight />
            </button>
          </Empty>
        ) : (
          data.runs.map((r) => (
            <button class="row" onClick={() => go("Privacy Engine", r.dataset)}>
              <FileText class="gold" />
              <div>
                {datasetLabel(
                  data,
                  data.datasets.find((d) => d.id === r.dataset),
                )}
              </div>
              <small>{date(r.created)}</small>
              <ArrowRight />
            </button>
          ))
        )}
      </section>
    </>
  );
}

export function Grid({ head, rows }) {
  return (
    <div class="scrolltable">
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th scope="col">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr>
              {row.map((c) => (
                <td>{c ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Strip({ items }) {
  return (
    <div class="panel pstats">
      {items.map(([name, value]) => (
        <div>
          <small>{name}</small>
          <b>{value}</b>
        </div>
      ))}
    </div>
  );
}
export function Notice({ children }) {
  return (
    <div class="notice">
      <CircleAlert size={17} />
      <div>{children}</div>
    </div>
  );
}
function Next({ children, click, disabled = false }) {
  return (
    <button class="primary" disabled={disabled} onClick={click}>
      {children}
      <ArrowRight size={16} />
    </button>
  );
}

function Overview({ profile: p, file }) {
  const [visible, show] = useState(false);
  return (
    <>
      <Strip
        items={[
          ["Records", num(p.rows)],
          ["Columns", p.columns.length],
          ["Missing cells", num(p.missing)],
          ["Duplicate rows", num(p.duplicates)],
          ["File size", bytes(file.size)],
        ]}
      />
      <section class="panel">
        <h3>
          <Database />
          Column profile
        </h3>
        <Grid
          head={[
            "Column",
            "Type",
            "Missing",
            "Distinct",
            "Cardinality",
            "Min – max",
            "Mean ± SD",
          ]}
          rows={p.columns.map((c) => [
            <strong>{c.name}</strong>,
            c.type,
            num(c.missing),
            num(c.distinct),
            pct(c.cardinality),
            c.minimum != null ? num(c.minimum) + " – " + num(c.maximum) : null,
            c.mean != null ? num(c.mean) + " ± " + num(c.sd) : null,
          ])}
        />
        <div class="caption">
          Cardinality is the share of distinct values among non-missing entries.
          Numeric summaries include values that may be codes.
        </div>
      </section>
      <section class="panel">
        <h3>
          <Table2 />
          Source preview{" "}
          <button class="link" onClick={() => show(!visible)}>
            {visible ? <EyeOff /> : <Eye />}
            {visible ? "Hide values" : "Reveal first rows"}
          </button>
        </h3>
        {visible ? (
          <Grid head={p.columns.map((c) => c.name)} rows={p.preview} />
        ) : (
          <div class="caption">
            Source values are hidden on screen. Reveal up to five rows in a
            private setting.
          </div>
        )}
      </section>
    </>
  );
}
function Select({ label, options, value, change }) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => change(e.target.value)}
    >
      {options.map((s) => (
        <option value={s}>{roleLabels[s] || s}</option>
      ))}
    </select>
  );
}
function NumberInput({ label, value, max = 50000, min = 0, change }) {
  return (
    <input
      type="number"
      aria-label={label}
      min={min}
      max={max}
      value={value}
      onInput={(e) =>
        change(e.target.value === "" ? "" : Number(e.target.value))
      }
    />
  );
}
export function Configure({
  profile,
  plan,
  update,
  submit,
  busy,
  safe = false,
}) {
  const { rules } = plan;
  function patch(i, fields) {
    update({
      ...plan,
      rules: rules.map((r, j) => (i === j ? { ...r, ...fields } : r)),
    });
  }
  const needsReview = (r, i) =>
    profile.columns[i].role === "Direct" && r.method !== "Remove";
  const pendingReview = rules.some(
    (r, i) => needsReview(r, i) && !r.falsePositive,
  );
  const unknown = rules.filter((r) => r.role === "Review").length;
  return (
    <>
      <section class="panel">
        <h3>
          <ShieldCheck />
          Column classification
        </h3>
        <div class="caption">
          Review every suggestion. Quasi-identifiers define groups for k.
          Retained sensitive fields are assessed separately. Direct identifiers
          are always removed.
        </div>
        <Grid
          head={[
            "Column & suggestion",
            "Classification",
            "Transformation",
            "Width",
            "Mask if count <",
          ]}
          rows={profile.columns.map((col, i) => {
            const r = rules[i],
              param = ["Prefix", "Interval", "Age band"].includes(r.method);
            return [
              <div class="suggest">
                <strong>{col.name}</strong>
                <small>
                  {roleLabels[col.role]} · {col.reason}
                </small>
                {needsReview(r, i) && (
                  <label class="ack">
                    <input
                      type="checkbox"
                      aria-label={"Confirm false positive for " + col.name}
                      checked={r.falsePositive === true}
                      onChange={(e) =>
                        patch(i, { falsePositive: e.target.checked })
                      }
                    />
                    I verified this field is a false positive.
                  </label>
                )}
              </div>,
              col.locked ? (
                "Direct · locked"
              ) : (
                <Select
                  label={"Classification for " + col.name}
                  value={r.role}
                  options={Object.keys(methods)}
                  change={(role) =>
                    patch(i, {
                      role,
                      falsePositive: false,
                      method:
                        col.role === "Direct" || r.role === "Direct"
                          ? "Remove"
                          : role === col.role
                            ? col.method
                            : ["Direct", "Review"].includes(role)
                              ? "Remove"
                              : "Keep",
                      width: col.method === "Prefix" ? 3 : 10,
                      rare: 0,
                    })
                  }
                />
              ),
              col.locked ? (
                "Remove"
              ) : (
                <Select
                  label={"Method for " + col.name}
                  value={r.method}
                  options={
                    safe
                      ? methods[r.role].filter((m) =>
                          m === "Interval"
                            ? [
                                "conditions",
                                "observations",
                                "medications",
                                "procedures",
                                "encounters",
                              ].includes(col.name)
                            : m === "Year"
                              ? col.type === "Date"
                              : m === "Age band"
                                ? col.name === "birth_date"
                                : m === "Prefix"
                                  ? col.name === "postal_code"
                                  : true,
                        )
                      : methods[r.role]
                  }
                  change={(method) =>
                    patch(i, {
                      method,
                      falsePositive: false,
                      width: method === "Prefix" ? 3 : 10,
                      rare: method === "Remove" ? 0 : r.rare,
                    })
                  }
                />
              ),
              param ? (
                <NumberInput
                  label={"Width for " + col.name}
                  value={r.width}
                  min={1}
                  max={r.method === "Prefix" ? (safe ? 3 : 20) : 1000000}
                  change={(width) => patch(i, { width })}
                />
              ) : null,
              r.method !== "Remove" ? (
                <NumberInput
                  label={"Rare threshold for " + col.name}
                  value={r.rare}
                  change={(rare) => patch(i, { rare })}
                />
              ) : null,
            ];
          })}
        />
        <div class="caption">
          Width sets the interval, years per age band or postal prefix length.
          Dates use YYYY-MM-DD. Age uses completed years today (UTC). A nonzero
          mask threshold blanks values occurring fewer times after
          generalisation, before group suppression.
        </div>
      </section>
      <section class="panel">
        <h3>
          <SlidersHorizontal />
          Privacy configuration
        </h3>
        <div class="options">
          <label>
            Target k{" "}
            <NumberInput
              label="Target k"
              min={2}
              value={plan.k}
              change={(k) => update({ ...plan, k })}
            />
          </label>
          <label>
            <input
              type="checkbox"
              checked={plan.suppress}
              onChange={(e) => update({ ...plan, suppress: e.target.checked })}
            />
            Remove groups smaller than k
          </label>
          <label>
            <input
              type="checkbox"
              checked={plan.pseudonym}
              onChange={(e) => update({ ...plan, pseudonym: e.target.checked })}
            />
            Add stable record tokens
          </label>
        </div>
        {plan.pseudonym && (
          <Notice>
            Tokens allow linkage across runs on this file. Treat the output as
            pseudonymised data.
          </Notice>
        )}
      </section>
      <section class="panel">
        <h3>
          <ShieldCheck />
          Transformation workspace
        </h3>
        <div class="runbar">
          <div>
            {rules.filter((r) => r.method === "Remove").length} columns to
            remove ·{" "}
            {
              rules.filter((r) => r.role === "Quasi" && r.method !== "Remove")
                .length
            }{" "}
            grouping fields
            <small>
              {pendingReview
                ? "Remove the flagged fields or confirm each false positive."
                : unknown
                  ? unknown +
                    " unclassified. Choose a classification for each field."
                  : safe
                    ? "Preview the patient-level projection before saving."
                    : "Running saves the latest assessment and preserves the source."}
            </small>
          </div>
          <Next disabled={busy || unknown > 0 || pendingReview} click={submit}>
            {safe ? "Preview transformations" : "Run assessment"}
          </Next>
        </div>
      </section>
    </>
  );
}

function Bars({ title, a, b }) {
  return (
    <div class="bars">
      <strong>{title}</strong>
      {[a, b].map((v, i) => (
        <div>
          <small>{i ? "After" : "Before"}</small>
          <span>
            <i style={{ width: 100 * (v ?? 0) + "%" }} />
          </span>
          <b>{pct(v)}</b>
        </div>
      ))}
    </div>
  );
}

export function RiskRows({ metrics, stage }) {
  const [offset, setOffset] = useState(0);
  if (!metrics?.below) return null;
  return (
    <details class="riskrows">
      <summary>
        {stage} · Inspect {num(metrics.below)} source rows below target k
      </summary>
      <Grid
        head={["Source record (starting at 1)", "Group size"]}
        rows={metrics.belowRows.slice(offset, offset + 10)}
      />
      {metrics.below > 10 && (
        <div class="between caption">
          <button
            class="link"
            disabled={offset === 0}
            onClick={() => setOffset(offset - 10)}
          >
            Previous
          </button>
          {offset + 1}–{Math.min(offset + 10, metrics.below)} of{" "}
          {num(metrics.below)}
          <button
            class="link"
            disabled={offset + 10 >= metrics.below}
            onClick={() => setOffset(offset + 10)}
          >
            Next
          </button>
        </div>
      )}
    </details>
  );
}
export function Assessment({ r, p }) {
  const { before: a, after: b, utility: u, plan } = r;
  const stages = [a, b];
  const attrs = Array.from(
    new Set(stages.flatMap((m) => m?.attributes.map((x) => x.name) || [])),
  );
  const metric = (m, n, key) => m?.attributes.find((x) => x.name === n)?.[key];
  const describe = (s) =>
    s.mean == null
      ? num(s.distinct) + " distinct"
      : num(s.mean) + " ± " + num(s.sd);
  return (
    <>
      <Strip
        items={[
          ["Minimum k", num(b?.minimum)],
          ["Meeting k ≥ " + plan.k, pct(b?.coverage)],
          ["Records retained", num(r.remaining)],
          ["Records removed", num(r.removed)],
          ["Values masked", num(r.masked.reduce((s, n) => s + n, 0))],
        ]}
      />
      <section class="panel">
        <h3>
          <ShieldCheck />
          Privacy assessment <small>{date(r.created)}</small>
        </h3>
        <div class="compare">
          <Bars
            title={"Meeting target k of " + plan.k}
            a={a?.coverage}
            b={b?.coverage}
          />
          <Bars title="Records retained" a={1} b={u.retention} />
        </div>
        <Grid
          head={[
            "Stage",
            "Min k",
            "Groups",
            "Small groups",
            "Rows below k",
            "Meeting k",
          ]}
          rows={stages.map((m, i) => [
            i ? "After" : "Before",
            num(m?.minimum),
            num(m?.groups),
            num(m?.small),
            num(m?.below),
            pct(m?.coverage),
          ])}
        />
        <div class="caption">
          Groups use identical quasi-identifier combinations including missing
          entries. Minimum k counts rows, so repeated individuals can inflate
          it. Matching groups can still reveal sensitive attributes. Removed
          grouping fields count only before transformation. A dash marks
          unavailable results.
        </div>
        <RiskRows stage="Before" metrics={a} />
        <RiskRows stage="After" metrics={b} />
        {attrs.length > 0 && (
          <>
            <Grid
              head={[
                "Sensitive attribute",
                "Min l before",
                "Min l after",
                "Max t before",
                "Max t after",
              ]}
              rows={attrs.map((n) => [
                n,
                ...["l", "t"].flatMap((key) =>
                  stages.map((m) =>
                    key === "t"
                      ? tv(metric(m, n, key))
                      : num(metric(m, n, key)),
                  ),
                ),
              ])}
            />
            <div class="caption">
              Distinct l counts observed values per group, ignoring frequency
              and similarity. Categorical t is the largest total variation
              distance from the overall distribution at each stage (0–1, missing
              included). It ignores category order. Both checks consider one
              field at a time and can miss joint disclosure. Numeric and date
              fields have no t score unless grouped into categories.
            </div>
          </>
        )}
      </section>
      <Notice>
        {r.warnings.map((w) => (
          <div>{w}</div>
        ))}
      </Notice>
      <section class="panel">
        <h3>
          <ChartNoAxesColumn />
          Utility analysis
        </h3>
        <div class="compare">
          <Bars title="Missing cells" a={u.beforeMissing} b={u.afterMissing} />
          <Bars title="Original columns retained" a={1} b={u.columns} />
        </div>
        <Grid
          head={[
            "Retained field",
            "Before",
            "After",
            "Categorical TV",
            "Masked",
          ]}
          rows={u.fields.map((x) => [
            x.name,
            describe(x.before),
            describe(x.after),
            tv(x.shift),
            num(r.masked[p.columns.findIndex((c) => c.name === x.name)]),
          ])}
        />
        <div class="caption">
          Rows suppressed {pct(u.suppression)} · Input cells changed or lost{" "}
          {pct(u.loss)}. Numeric fields show mean ± population SD. Total
          variation compares label frequencies including blanks. Relabelling can
          produce a distance of 1. Added tokens are excluded.
        </div>
      </section>
      <section class="panel">
        <h3>
          <Table2 />
          Output preview
        </h3>
        {r.remaining ? (
          <Grid head={r.names} rows={r.preview} />
        ) : (
          <div class="caption">No records remain.</div>
        )}
      </section>
    </>
  );
}

function Exports({ result: r, download }) {
  const [checked, check] = useState(false);
  return (
    <section class="panel">
      <h3>
        <Download />
        Export centre
      </h3>
      <div class="padded">
        <strong>
          {r.plan.pseudonym ? "Pseudonymised" : "Transformed"} dataset ·{" "}
          {num(r.remaining)} rows · {r.names.length} columns
        </strong>
        <p>
          CSV quotes all fields and protects formula-like prefixes with an
          apostrophe. JSON preserves field text and uses null for missing
          values. The report includes column names and aggregate statistics.
        </p>
        <Notice>
          {r.warnings.map((w) => (
            <div>{w}</div>
          ))}
        </Notice>
        <label class="ack">
          <input
            type="checkbox"
            checked={checked}
            onChange={(e) => check(e.target.checked)}
          />
          I reviewed the output and understand the residual disclosure risks.
        </label>
        <div class="actions">
          {[
            ["csv", FileSpreadsheet],
            ["json", FileJson],
            ["pdf", FileText],
          ].map(([fmt, Icon]) => (
            <button
              disabled={fmt !== "pdf" && (!checked || !r.remaining)}
              class={fmt === "pdf" ? "primary" : "secondary"}
              onClick={() => download(fmt)}
            >
              <Icon />
              Download {fmt.toUpperCase()}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

function suggested(p) {
  return {
    k: 3,
    suppress: false,
    pseudonym: false,
    rules: p.columns.map(({ role, method }) => ({
      role,
      method,
      width: method === "Prefix" ? 3 : 10,
      rare: 0,
    })),
  };
}
export function Privacy({ data, selected, go, send, busy, error, resetError }) {
  const files = data.datasets.filter((d) => ["CSV", "JSON"].includes(d.kind));
  const [id, choose] = useState(selected ?? files[0]?.id);
  const file = files.find((x) => x.id === id);
  const [response, receive] = useState(null);
  const [step, stepTo] = useState(0);
  const [plan, setPlan] = useState(null);
  const start = useRef();
  const move = (idx) => {
    stepTo(idx);
    resetError();
    start.current?.closest("main").scrollTo(0, 0);
  };
  const load = () =>
    send({ action: "profile", id }, (value) => {
      receive(value);
      setPlan(
        value.result?.plan ?? value.reviewPlan ?? suggested(value.profile),
      );
      move(value.result ? 2 : value.reviewPlan ? 1 : 0);
    });
  useEffect(() => {
    if (file) load();
  }, [id]);
  const { profile: p, result: r } = response || {};
  const dirty = r && JSON.stringify(r.plan) !== JSON.stringify(plan);
  function submit() {
    send({ action: "protect", id, plan }, (value) => {
      receive(value);
      setPlan(value.result.plan);
      move(2);
    });
  }
  return (
    <div ref={start} class="privacy">
      <div class="between">
        <div>
          <div class="kicker">PRAJÑA Privacy</div>
          <h1>Privacy Engine</h1>
        </div>
        <button
          class="secondary"
          onClick={() => go("Data Import", file?.project)}
        >
          <Upload />
          Import data
        </button>
      </div>
      <section class="panel">
        <button class="row" onClick={() => go("Privacy Engine", "safe")}>
          <ShieldCheck class="gold" />
          <div>
            <strong>PRAJÑA SAFE</strong>
            <small>Synthea archives · CSV, FHIR STU3, DSTU2 and C-CDA</small>
          </div>
          Open SAFE <ArrowRight />
        </button>
      </section>
      {!files.length ? (
        <section class="panel">
          <Empty icon={Database} title="No tabular datasets yet">
            Import a CSV or flat JSON file to begin a privacy assessment.
          </Empty>
        </section>
      ) : (
        <>
          <label class="source">
            Dataset
            <select
              aria-label="Dataset"
              value={id}
              onChange={(e) => {
                choose(e.target.value);
                receive(null);
                move(0);
              }}
            >
              {files.map((d) => (
                <option value={d.id}>{datasetLabel(data, d)}</option>
              ))}
            </select>
          </label>
          {p && (
            <>
              <div class="steps">
                {labels.map((label, i) => (
                  <button
                    disabled={i >= 2 && (!r || dirty)}
                    aria-current={i === step ? "step" : undefined}
                    onClick={() => move(i)}
                  >
                    <b>{i < step ? <Check size={14} /> : i + 1}</b>
                    {label}
                  </button>
                ))}
              </div>
              {response.reviewMessage && (
                <Notice>
                  Saved assessment needs a new review. {response.reviewMessage}
                </Notice>
              )}
              {step === 0 ? (
                <Overview profile={p} file={file} />
              ) : step === 1 ? (
                <Configure
                  {...{ profile: p, plan, update: setPlan, submit, busy }}
                />
              ) : step === 2 ? (
                <Assessment r={r} p={p} />
              ) : (
                <Exports
                  result={r}
                  download={(format) =>
                    send({
                      action: "exportPrivacy",
                      id,
                      format,
                      created: r.created,
                    })
                  }
                />
              )}
            </>
          )}
          {error && (
            <p role="alert">
              {error}{" "}
              {!p && (
                <button class="link" onClick={load}>
                  Retry
                </button>
              )}
            </p>
          )}
          {p && (
            <div class="between">
              <div>
                {step > 0 && (
                  <button class="link" onClick={() => move(step - 1)}>
                    <ArrowLeft size={16} />
                    {labels[step - 1]}
                  </button>
                )}
              </div>
              {step === 0 ? (
                <Next click={() => move(1)}>Review columns</Next>
              ) : step === 2 ? (
                <Next click={() => move(3)}>Export results</Next>
              ) : dirty ? (
                <button
                  class="link"
                  onClick={() => {
                    setPlan(r.plan);
                    move(2);
                  }}
                >
                  Restore saved assessment
                </button>
              ) : null}
            </div>
          )}
        </>
      )}
    </div>
  );
}
