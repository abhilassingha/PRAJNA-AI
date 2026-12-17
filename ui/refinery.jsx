import { useEffect, useState, useRef } from "preact/hooks";
import {
  ArrowRight,
  Database,
  Upload,
  Layers3,
  ChartColumn,
  Download,
  ShieldCheck,
  History,
  SlidersHorizontal,
  FileChartColumn,
  BookOpen,
} from "lucide-preact";
import { Empty, date } from "./dashboard";

const tabs = [
  "Profile",
  "Clean",
  "Harmonise",
  "Outliers",
  "Features",
  "Readiness",
  "ML preparation",
  "History",
  "Export",
];
const clean = [
  "Deduplicate",
  "Drop missing",
  "Mean",
  "Median",
  "Mode",
  "Numeric constant",
  "Text constant",
  "Trim spaces",
  "Lowercase",
  "Uppercase",
  "Convert",
  "Date / time",
  "Rename",
  "Drop column",
  "Exclude invalid dates",
  "Exclude invalid numbers",
  "Filter",
  "Multiply",
  "Add",
];
const features = [
  "Ratio",
  "Difference",
  "Sum",
  "Product",
  "Year",
  "Month",
  "Day",
  "Log",
  "Standardise",
  "Indicator",
  "One-hot",
  "Ordinal",
  "Group",
];
const when = ["ISO date", "Day first", "Month first", "ISO timestamp", "Time"];
const labels = {
  Deduplicate: "Remove duplicate rows",
  Mean: "Fill missing · mean",
  Median: "Fill missing · median",
  Mode: "Fill missing · mode",
  "Numeric constant": "Fill missing · numeric constant",
  "Text constant": "Fill missing · text constant",
  "Drop missing": "Remove rows with missing values",
  Convert: "Change type",
  Map: "Map terms or categories",
  Units: "Convert units",
  Group: "Group categories",
  Standardise: "Scale to z-scores",
  Indicator: "Binary indicator",
  Log: "Natural logarithm",
  "Date / time": "Standardise date or time",
};
const fmt = (x) =>
  typeof x === "number"
    ? x.toLocaleString("en", { maximumSignificantDigits: 6 })
    : (x ?? "—");
const fileLabel = (data, f) =>
  data.projects.find((p) => p.id === f.project)?.name + " / " + f.name;
function Field({
  title,
  value,
  change,
  options,
  type = "text",
  hint,
  optional,
  labels = {},
}) {
  const attrs = {
    "aria-label": title,
    value: value ?? "",
    required: !optional,
  };
  return (
    <label>
      {title}
      {options ? (
        <select {...attrs} onChange={(e) => change(e.target.value)}>
          {options.map((o) => {
            const [v, t] = Array.isArray(o)
              ? o
              : [o, Object.hasOwn(labels, o) ? labels[o] : o];
            return <option value={v}>{t}</option>;
          })}
        </select>
      ) : type === "area" ? (
        <textarea
          {...attrs}
          rows="4"
          maxLength={8192}
          onInput={(e) => change(e.target.value)}
        />
      ) : (
        <input
          {...attrs}
          type={type}
          step="any"
          onInput={(e) => change(e.target.value)}
        />
      )}
      {hint && <small>{hint}</small>}
    </label>
  );
}
function Table({ head, rows }) {
  return (
    <div class="scrolltable" tabIndex="0">
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr>
              {row.map((v) => (
                <td>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Bars({ pairs }) {
  const max = Math.max(...pairs.map((p) => p[1]), 1);
  return (
    <div class="r-bars">
      {pairs.map(([k, v]) => (
        <div>
          <span>{k}</span>
          <progress value={v} max={max} />
          <b>{fmt(v)}</b>
        </div>
      ))}
    </div>
  );
}
function Profile({ p }) {
  const [index, set] = useState(0),
    c = p.columns[index],
    d = c.distribution;
  return (
    <>
      <div class="r-grid">
        <section class="panel">
          <h3>
            <Layers3 />
            Column profile
          </h3>
          <Table
            head={["Column", "Type", "Missing", "Unique", "Review"]}
            rows={p.columns.map((v, i) => [
              <button
                class="link"
                aria-pressed={index === i}
                onClick={() => set(i)}
              >
                {v.name}
              </button>,
              v.type,
              v.missing + " · " + fmt(v.missingPercent) + "%",
              v.unique,
              v.role,
            ])}
          />
          <div class="caption">
            Select a column to inspect its distribution. Empty cells and nulls
            count as missing. Literal markers such as NA, N/A and unknown remain
            values.
          </div>
        </section>
        <section class="panel">
          <h3>
            <ChartColumn />
            {c.name}
          </h3>
          <div class="r-body">
            <strong>
              {c.type} · {c.role}
            </strong>
            {c.flags.map((x) => (
              <div class="gold">{x}</div>
            ))}
            {c.duplicateOf && <div>Same values as {c.duplicateOf}</div>}
            <div>
              {c.numericCount} numeric · {c.markers} literal markers
            </div>
            <div>
              Dates · {c.dates.valid} parsed · {c.dates.invalid} invalid ·{" "}
              {c.dates.ambiguous} ambiguous
            </div>
            {d && (
              <div class="r-numbers">
                {Object.entries(d).map(([k, v]) => (
                  <div>
                    <small>{k.toUpperCase()}</small>
                    <b>{fmt(v)}</b>
                  </div>
                ))}
              </div>
            )}
            {!!c.frequencies.length && (
              <>
                <small>Most frequent values · up to 20</small>
                <Bars pairs={c.frequencies} />
              </>
            )}
            {c.role === "Direct" && (
              <small>
                Possible identifier. Values hidden from profile and excluded
                from data exports.
              </small>
            )}
          </div>
        </section>
      </div>
    </>
  );
}
function Checks({ checks: c, split }) {
  const d = c.distribution;
  return (
    <div class="r-body">
      <strong>Research readiness · {c.target || "No target"}</strong>
      <small>{c.heuristic} Preparation offers no performance guarantee.</small>
      {c.warnings.map((w) => (
        <div class="gold">{w}</div>
      ))}
      {!!c.suspects.length && (
        <div>Review for leakage · {c.suspects.join(", ")}</div>
      )}
      {!!c.highCardinality.length && (
        <div>High cardinality · {c.highCardinality.join(", ")}</div>
      )}
      {Object.entries(c.repeated).map(([k, n]) => (
        <div>
          {k} · {n} repeat observations
        </div>
      ))}
      {d && (
        <>
          <b>
            {d.classes} classes · {d.missing} missing targets
          </b>
          <small>Up to 50 most frequent targets</small>
          <Bars pairs={d.counts} />
        </>
      )}
      {!!c.correlations.length && (
        <Table
          head={["Field", "Field", "Pearson r", "Pairs"]}
          rows={c.correlations}
        />
      )}
      {split && (
        <div class="r-callout">
          <strong>
            {split.train} train · {split.test} test · {split.width} output
            fields
          </strong>
          <div>
            Distinct targets · {split.trainingClasses} train ·{" "}
            {split.testClasses} test
          </div>
          <div>Shared feature patterns · {split.overlap}</div>
          <div>
            Overlapping identifier fields ·{" "}
            {split.sharedIdentifiers.join(", ") || "None detected"}
          </div>
          {Object.entries(split.unseen).map(([k, v]) => (
            <div>
              {k} · {v} unseen test values encoded as zeros
            </div>
          ))}
          {(split.overlap > 0 || split.sharedIdentifiers.length > 0) && (
            <strong>Review possible contamination before use.</strong>
          )}
        </div>
      )}
    </div>
  );
}
function Reference({ data, request, selected, page, update }) {
  const [passage, set] = useState(null);
  return (
    <>
      <Field
        optional
        title="Knowledge reference"
        value={selected}
        options={[
          ["", "No linked document"],
          ...data.documents.map((d) => [d.id, d.title]),
        ]}
        change={(v) => {
          set(null);
          update(v, "1");
        }}
      />
      {selected && (
        <>
          <Field
            title="Physical PDF page"
            type="number"
            value={page}
            change={(v) => {
              set(null);
              update(selected, v);
            }}
          />
          <button
            type="button"
            class="link"
            onClick={() =>
              request(
                "refReference",
                { document: selected, page: Number(page) },
                set,
              )
            }
          >
            <BookOpen />
            Inspect passage
          </button>
          {passage && (
            <div class="r-callout">
              {passage.title} · PDF page {passage.page}
              <p>{passage.excerpt}</p>Review the original page. A citation
              cannot establish equivalence.
            </div>
          )}
        </>
      )}
    </>
  );
}
function Tools({ tab, names, data, preview, request }) {
  const options =
    tab === "Clean"
      ? clean
      : tab === "Harmonise"
        ? ["Map", "Units", "Date / time"]
        : tab === "Features"
          ? features
          : ["Exclude outliers"];
  const [op, choose] = useState(options[0]),
    [config, set] = useState({}),
    [link, attach] = useState({ document: "", page: "1" }),
    [result, show] = useState(null);
  const map = ["Map", "Group"].includes(op),
    feature = tab === "Features",
    out = tab === "Outliers";
  const s = { op };
  function field(k, title, options, type, hint, initial) {
    s[k] = config[k] ?? initial ?? options?.[0] ?? "";
    return (
      <Field
        {...{ title, options, type, hint }}
        value={s[k]}
        change={(v) => {
          set({ ...config, [k]: v });
          show(null);
        }}
      />
    );
  }
  return (
    <section class="panel">
      <h3>
        <SlidersHorizontal />
        {
          {
            Clean: "Cleaning workspace",
            Harmonise: "Clinical harmonisation",
            Features: "Feature engineering",
            Outliers: "Outlier analysis",
          }[tab]
        }
      </h3>
      <form
        class="r-body"
        onSubmit={(e) => {
          e.preventDefault();
          if (out && !result) request("refOutliers", s, show);
          else preview(s, map ? { ...link, page: Number(link.page) } : {});
        }}
      >
        <div class="r-fields">
          {!out && (
            <Field
              title="Operation"
              options={options}
              labels={labels}
              value={op}
              change={(v) => {
                choose(v);
                set({});
                attach({ document: "", page: "1" });
              }}
            />
          )}
          {op !== "Deduplicate" && field("column", "Source column", names)}
          {["Ratio", "Difference", "Sum", "Product"].includes(op) &&
            field(
              "other",
              op === "Ratio" ? "Denominator" : "Second column",
              names,
            )}
          {(feature || op === "Rename" || op === "Units") &&
            field("name", feature ? "Feature name" : "New column name")}
          {op === "Convert" &&
            field("type", "Destination type", [
              "Integer",
              "Number",
              "Text",
              "Boolean",
            ])}
          {[
            "Year",
            "Month",
            "Day",
            "Date / time",
            "Exclude invalid dates",
          ].includes(op) &&
            field(
              "format",
              "Input format",
              feature ? when.slice(0, -1) : when,
              undefined,
              "ISO uses YYYY-MM-DD. Day or month first uses slashes. Time uses HH:MM:SS.",
            )}
          {op === "Filter" &&
            field("operator", "Keep rows matching", [
              "=",
              "≠",
              ">",
              "<",
              "≥",
              "≤",
              "Contains",
            ])}
          {[
            "Filter",
            "Multiply",
            "Add",
            "Numeric constant",
            "Text constant",
            "Indicator",
          ].includes(op) &&
            field("value", op === "Indicator" ? "Positive category" : "Value")}
          {["Ordinal", "One-hot"].includes(op) &&
            field(
              "levels",
              "Ordered categories",
              null,
              "area",
              "One per line. Ordinal starts at 0. Indicator suffixes start at 1.",
            )}
          {op === "Units" && field("rule", "Source → destination", data.units)}
          {out &&
            field("method", "Detection method", [
              "IQR",
              "Z-score",
              "Modified Z",
            ])}
          {out &&
            field(
              "threshold",
              "Threshold",
              null,
              "number",
              null,
              config.method === "Modified Z"
                ? "3.5"
                : config.method === "Z-score"
                  ? "3"
                  : "1.5",
            )}
          {map && (
            <>
              {field(
                "pairs",
                "Mapping dictionary",
                null,
                "area",
                "One source => destination per line. Exact matches only.",
              )}
              {field("authority", "Mapping source")}
              {field("version", "Dictionary version")}
              <Reference
                {...{
                  data,
                  request,
                  selected: link.document,
                  page: link.page,
                  update: (document, page) => attach({ document, page }),
                }}
              />
            </>
          )}
        </div>
        {op === "Deduplicate" && (
          <small>
            Keep the first occurrence of each complete row in source order.
          </small>
        )}
        {op === "Filter" && (
          <small>
            Equality and contains compare exact text. Ordered comparisons
            require numbers. Missing rows are excluded.
          </small>
        )}
        {op === "Units" && (
          <small>
            Verify the source unit for every row and include the destination
            unit in the new column name.
          </small>
        )}
        {map && (
          <small>
            Review sex, gender and clinical terms independently. Unmapped and
            ambiguous values stay unchanged.
          </small>
        )}
        {feature && (
          <small>
            Derived features keep the original field. Ratios divide the first
            field by the second. Differences subtract the second from the first.
            Missing inputs stay missing.
          </small>
        )}
        {["Mean", "Median", "Mode", "Standardise"].includes(op) && (
          <div class="r-callout">
            Whole-table operation for exploration. For a holdout, use
            training-only preprocessing in ML preparation instead.
          </div>
        )}
        {out && (
          <div class="r-callout">
            Statistical outliers may be valid clinical observations. Review the
            source before exclusion. Statistical exclusion blocks ML preparation
            until undone.
          </div>
        )}
        {result && (
          <>
            <strong>
              {result.count} flagged · bounds {fmt(result.low)} to{" "}
              {fmt(result.high)}
            </strong>
            <Bars
              pairs={result.bins.map((v, i) => [
                fmt(result.edges[i]) + " – " + fmt(result.edges[i + 1]),
                v,
              ])}
            />
            {!!result.count && (
              <Table
                head={["Row · first 20", "Value"]}
                rows={result.examples}
              />
            )}
          </>
        )}
        <div class="actions">
          <button class="primary" disabled={result?.count === 0}>
            {out
              ? result
                ? "Preview exclusion"
                : "Check outliers"
              : "Preview change"}{" "}
            <ArrowRight />
          </button>
        </div>
      </form>
    </section>
  );
}
function Research({ tab, r, names, allowed, preview }) {
  const ml = tab === "ML preparation";
  const [s, set] = useState({
    target: "",
    group: "",
    numeric: [],
    categorical: [],
    split: r.settings.group ? "Group" : "Random",
    percent: 20,
    seed: 42,
    scale: true,
    impute: "Median",
    ...r.settings,
  });
  function change(k, v) {
    const next = { ...s, [k]: v };
    if (k === "group") next.split = v ? "Group" : "Random";
    for (const t of ["numeric", "categorical"])
      next[t] = next[t].filter((n) => n !== next.target && n !== next.group);
    set(next);
  }
  const { target, group } = s;
  return (
    <section class="panel">
      <h3>
        <FileChartColumn />
        {ml ? "ML preparation" : "Statistical readiness"}
      </h3>
      <form
        class="r-body"
        onSubmit={(e) => {
          e.preventDefault();
          preview(
            ml
              ? {
                  op: "Prepare",
                  settings: {
                    ...s,
                    seed: Number(s.seed),
                    percent: Number(s.percent),
                  },
                }
              : { op: "Assess", settings: { target, group } },
          );
        }}
      >
        <div class="r-fields">
          <Field
            title="Target variable"
            value={target}
            options={[
              ["", "Choose target"],
              ...allowed.filter((n) => n !== group),
            ]}
            change={(v) => change("target", v)}
          />
          <Field
            title="Subject field"
            optional
            value={group}
            options={[
              ["", "No grouping"],
              ...names.filter((n) => n !== target),
            ]}
            change={(v) => change("group", v)}
          />
          {ml && (
            <>
              <Field
                title="Split method"
                options={group ? ["Group"] : ["Random", "Stratified"]}
                value={s.split}
                change={(v) => change("split", v)}
              />
              <Field
                title="Test percentage"
                type="number"
                value={s.percent}
                change={(v) => change("percent", v)}
              />
              <Field
                title="Random seed"
                type="number"
                value={s.seed}
                change={(v) => change("seed", v)}
              />
              <Field
                title="Numeric imputation"
                value={s.impute}
                options={["Median", "Mean"]}
                change={(v) => change("impute", v)}
              />
              <Field
                title="Numeric scaling"
                value={s.scale ? "Standardise" : "None"}
                options={["Standardise", "None"]}
                change={(v) => change("scale", v === "Standardise")}
              />
            </>
          )}
        </div>
        {ml && (
          <>
            <strong>Choose features</strong>
            <small>
              Fit on training rows only. Categorical fields use training mode
              and one-hot encoding. Unseen test levels map to zeros. Use subject
              grouping for repeated measures.
            </small>
            <div class="r-fields">
              {allowed
                .filter((n) => n !== target && n !== group)
                .map((n) => (
                  <Field
                    title={"Feature · " + n}
                    options={[
                      ["", "Exclude"],
                      ["numeric", "Numeric"],
                      ["categorical", "Categorical"],
                    ]}
                    optional
                    value={
                      s.numeric.includes(n)
                        ? "numeric"
                        : s.categorical.includes(n)
                          ? "categorical"
                          : ""
                    }
                    change={(v) => {
                      const next = { ...s };
                      for (const t of ["numeric", "categorical"])
                        next[t] =
                          v === t
                            ? [...s[t].filter((x) => x !== n), n]
                            : s[t].filter((x) => x !== n);
                      set(next);
                    }}
                  />
                ))}
            </div>
          </>
        )}
        <div>
          <button class="primary">
            {ml ? "Preview split" : "Preview assessment"}
            <ArrowRight />
          </button>
        </div>
      </form>
      <Checks checks={r.checks} split={r.split} />
    </section>
  );
}
function Preview({ v, apply, cancel }) {
  const show = (pairs) =>
    pairs === null
      ? "Row excluded"
      : pairs.length
        ? pairs.map(([k, x]) => (
            <div>
              {k} · {x === null ? "Missing" : JSON.stringify(x)}
            </div>
          ))
        : "Column removed";
  return (
    <section class="panel r-preview">
      <h3>Review before applying · {v.spec.op}</h3>
      <div class="r-body">
        <strong>
          {v.rows} affected rows · {v.columns} columns · {v.remaining} rows
          after
        </strong>
        {v.undo && (
          <div>
            Undo {v.undo} · {v.before.join(" × ")} → {v.after.join(" × ")}
          </div>
        )}
        {v.examples?.length > 0 && (
          <Table
            head={["Row", "Before", "After"]}
            rows={v.examples.map((x) => [x.row, show(x.before), show(x.after)])}
          />
        )}
        {v.reviewRows > 0 && (
          <>
            <div class="gold">
              {v.reviewRows} rows require review. Unresolved values stay
              unchanged.
            </div>
            <Table
              head={["Issue", "Value · first 30", "Rows"]}
              rows={v.review}
            />
          </>
        )}
        {v.reference && (
          <div>
            {v.reference.title} · PDF page {v.reference.page}
          </div>
        )}
        {v.checks && <Checks checks={v.checks} split={v.split} />}
        <details>
          <summary>Configuration and parameters</summary>
          <pre>{JSON.stringify(v.config || v.spec, null, 2)}</pre>
        </details>
        <small>
          Review the parameters and sample. Confirming saves the step and
          replaces the current readiness or split settings. Source bytes stay
          unchanged. Undo is available in History.
        </small>
        <div class="actions">
          <button class="primary" onClick={apply}>
            Confirm and apply
          </button>
          <button class="secondary" onClick={cancel}>
            Cancel preview
          </button>
        </div>
      </div>
    </section>
  );
}
function Log({ r, preview }) {
  return (
    <section class="panel">
      <h3>
        <History />
        Transformation history
      </h3>
      <div class="r-body">
        <small>
          {r.steps} active steps · Undone operations remain in the audit
          history.
        </small>
        {!!r.steps && (
          <div>
            <button class="secondary" onClick={() => preview({ op: "Undo" })}>
              Preview undo
            </button>
          </div>
        )}
        {!r.history.length && <p>Confirmed steps will appear here.</p>}
        {r.history.map((e, i) => (
          <details>
            <summary>
              {i + 1} · {e.spec.op} · {e.rows} rows · {date(e.created)}
            </summary>
            <pre>{JSON.stringify(e, null, 2)}</pre>
          </details>
        ))}
      </div>
    </section>
  );
}
const outputs = [
  ["clean-csv", "Cleaned CSV"],
  ["clean-json", "Cleaned JSON"],
  ["profile", "Dataset profile"],
  ["history", "Transformation log"],
  ["dictionary", "Harmonisation dictionary"],
  ["features", "Feature metadata"],
  ["readiness", "Readiness report"],
  ["train", "Training CSV"],
  ["test", "Test CSV"],
  ["preprocessing", "Preprocessing config"],
];
function Exports({ r, allowed, request }) {
  const [fields, select] = useState([]),
    [confirmed, accept] = useState(false);
  return (
    <section class="panel">
      <h3>
        <Download />
        Export centre
      </h3>
      <div class="r-body">
        <strong>Fields for cleaned CSV and JSON</strong>
        <small>
          Choose each field explicitly. Possible identifiers are excluded.
          Training and test files use the confirmed features and target.
          Download the readiness report for source and pipeline hashes.
        </small>
        <div class="r-fields">
          {allowed.map((n) => (
            <label class="r-check">
              <input
                type="checkbox"
                checked={fields.includes(n)}
                onChange={(e) => {
                  select(
                    e.target.checked
                      ? [...fields, n]
                      : fields.filter((k) => k !== n),
                  );
                  accept(false);
                }}
              />
              {n}
            </label>
          ))}
        </div>
        <div class="r-callout">
          Inspect all data before sharing. Reports and logs can contain category
          values, headings, mapping text and small counts. CSV protects formula
          prefixes. JSON preserves text and explicit type changes.
        </div>
        <label class="r-check">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => accept(e.target.checked)}
          />
          I reviewed the fields and disclosure risks.
        </label>
        <div class="actions">
          {outputs.map(([format, title], i) => (
            <button
              class="secondary"
              disabled={
                !confirmed || (i < 2 && !fields.length) || (i >= 7 && !r.split)
              }
              onClick={() =>
                request("refExport", { format, fields, confirmed })
              }
            >
              <Download />
              {title}
            </button>
          ))}
        </div>
        {!r.split && (
          <small>
            Confirm a split in ML preparation to unlock partition and
            preprocessing downloads.
          </small>
        )}
      </div>
    </section>
  );
}
export function Transfer({ data, send, go, visionKey }) {
  const [source, select] = useState(""),
    [confirmed, check] = useState(false);
  const options = visionKey
    ? data.projects.map((p) => [p.id, p.name])
    : [
        ...data.runs.map((r) => ["Privacy", r.dataset, r.created]),
        ...data.reviews.map((r) => ["Clinical", r.dataset, r.updated]),
      ].map(([engine, id, stamp]) => [
        engine + id,
        engine +
          " · " +
          fileLabel(
            data,
            data.datasets.find((f) => f.id === id),
          ) +
          " · " +
          date(stamp),
        engine,
        id,
        stamp,
      ]);
  const item = options.find((o) => o[0] === source);
  return (
    <details class="r-transfer">
      <summary>
        {visionKey
          ? "Send scores to Data Refinery"
          : "Use a Privacy export or reviewed Clinical note"}
      </summary>
      <div class="r-body">
        {options.length ? (
          <>
            <Field
              title={visionKey ? "Destination project" : "Reviewed source"}
              value={source}
              options={[["", "Choose source or project"], ...options]}
              change={(v) => {
                select(v);
                check(false);
              }}
            />
            <small>
              {visionKey
                ? "Store one row of uncalibrated research scores and technical metadata. No image or validated labels."
                : "Store a separate JSON snapshot in its original project. Stable tokens allow linkage. Clinical mentions may contain identifiers. No automatic joins."}{" "}
              The copy persists even if you delete its source file.
            </small>
            <label class="r-check">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => check(e.target.checked)}
              />
              I reviewed this source and accept the disclosure risks.
            </label>
            <div>
              <button
                class="secondary"
                disabled={!confirmed || !item}
                onClick={() =>
                  send(
                    {
                      action: "refTransfer",
                      engine: visionKey ? "Vision" : item[2],
                      source: visionKey || item[3],
                      stamp: item[4],
                      project: visionKey ? source : null,
                      confirmed,
                    },
                    (res) => go("Data Refinery", res.dataset),
                  )
                }
              >
                Create research snapshot
              </button>
            </div>
          </>
        ) : (
          <small>
            {visionKey
              ? "Create a project first."
              : "Save a Privacy assessment or review a project TXT in Clinical first."}
          </small>
        )}
      </div>
    </details>
  );
}
export function ResearchReports({ data, go }) {
  return (
    <section class="panel space">
      <h3>
        <FileChartColumn />
        Research readiness
      </h3>
      {data.refinery.length ? (
        data.refinery.map((item) => (
          <button
            class="row"
            onClick={() => go("Data Refinery", { report: item.dataset })}
          >
            <FileChartColumn />
            <div>
              {fileLabel(
                data,
                data.datasets.find((f) => f.id === item.dataset),
              )}
            </div>
            <small>Revision {item.revision}</small>
            <ArrowRight />
          </button>
        ))
      ) : (
        <div class="padded">
          Confirm a Refinery step to revisit its readiness report here.
        </div>
      )}
    </section>
  );
}
export default function Refinery(props) {
  const { data, selected, send, go, error, resetError } = props;
  const files = data.datasets.filter((f) => ["CSV", "JSON"].includes(f.kind));
  const [id, choose] = useState(selected?.report || selected || ""),
    [r, receive] = useState(null),
    [tab, move] = useState(selected?.report ? "Readiness" : "Profile"),
    [v, setPreview] = useState(null);
  const anchor = useRef();
  function request(action, params, done) {
    send({ action, id, revision: r?.metadata.revision, ...params }, done);
  }
  function reset() {
    setPreview(null);
    resetError();
  }
  function open() {
    reset();
    receive(null);
    if (id) request("refOpen", {}, receive);
  }
  useEffect(open, [id]);
  useEffect(() => {
    if (v || error) anchor.current?.scrollIntoView({ block: "nearest" });
  }, [v, error]);
  function preview(spec, extra = {}) {
    request("refPreview", { spec, ...extra }, setPreview);
  }
  function apply() {
    request("refApply", { ticket: v.ticket, confirmed: true }, (next) => {
      reset();
      receive(next);
    });
  }
  const p = r?.profile,
    names = p?.columns.map((c) => c.name) || [],
    allowed = names.filter((n) => !r.blocked.includes(n));
  const common = { r, names, allowed, tab, preview, request, data };
  return (
    <div class="privacy refinery">
      <div class="between">
        <div>
          <div class="kicker">PRAJÑA Refinery</div>
          <h1>Data Refinery</h1>
        </div>
        <button class="secondary" onClick={() => go("Data Import")}>
          <Upload />
          Import data
        </button>
      </div>
      <section class="panel r-body">
        <div class="r-source">
          <Field
            title="Research dataset"
            value={id}
            optional
            options={[
              ["", "Select CSV or flat JSON"],
              ...files.map((f) => [f.id, fileLabel(data, f)]),
            ]}
            change={(key) => {
              choose(key);
              move("Profile");
            }}
          />
          {id && (
            <button class="secondary" onClick={open}>
              Reopen
            </button>
          )}
          <a
            class="link"
            href={
              "data:text/csv;charset=utf-8," +
              encodeURIComponent(data.refineryDemo)
            }
            download="refinery-demo.csv"
          >
            <Download />
            Demo CSV
          </a>
        </div>
        <Transfer {...props} />
        {r && (
          <small>
            <ShieldCheck /> {r.metadata.engine} · {r.metadata.status} · Revision{" "}
            {r.metadata.revision} · Original preserved
          </small>
        )}
      </section>
      {!id && (
        <section class="panel padded">
          <Empty icon={Database} title="Select or import a research table">
            Inspect columns, preview reversible changes and prepare a
            reproducible split. No files are combined.
          </Empty>
        </section>
      )}
      {p && (
        <>
          <div class="panel pstats">
            {[
              ["Rows", p.rows],
              ["Columns", p.width],
              ["Missing cells", p.missing],
              ["Duplicate rows", p.duplicates],
              ["Active steps", r.steps],
            ].map(([k, n]) => (
              <div>
                <small>{k}</small>
                <b>{fmt(n)}</b>
              </div>
            ))}
          </div>
          <div class="r-tabs">
            {tabs.map((t) => (
              <button
                aria-pressed={t === tab}
                onClick={() => {
                  reset();
                  move(t);
                }}
              >
                {t}
              </button>
            ))}
          </div>
        </>
      )}
      <div ref={anchor}>
        {error && (
          <div class="r-callout" role="alert">
            {error}
          </div>
        )}
        {v && <Preview {...{ v, apply, cancel: reset }} />}
      </div>
      {p && (
        <div key={id + ":" + tab + ":" + r.metadata.revision} hidden={!!v}>
          {tab === "Profile" ? (
            <Profile p={p} />
          ) : tab === "History" ? (
            <Log {...common} />
          ) : tab === "Export" ? (
            <Exports {...common} />
          ) : ["Readiness", "ML preparation"].includes(tab) ? (
            <Research {...common} />
          ) : (
            <Tools {...common} />
          )}
        </div>
      )}
    </div>
  );
}
