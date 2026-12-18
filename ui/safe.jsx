import { useState, useRef } from "preact/hooks";
import {
  ShieldCheck,
  FileArchive,
  ArrowRight,
  ArrowLeft,
  Layers3,
  ChartNoAxesColumn,
  Download,
  Table2,
  Check,
} from "lucide-preact";
import {
  Grid,
  Strip,
  Notice,
  Configure,
  Assessment,
  RiskRows,
  num,
  tv,
  pct,
} from "./privacy";
import { bytes } from "./dashboard";

const pages = [
  "Dataset",
  "Profiling",
  "Privacy risk",
  "Anonymisation",
  "Privacy & utility",
  "Export centre",
];
const formats = {
  CSV: "Synthea CSV",
  STU3: "FHIR STU3",
  DSTU2: "FHIR DSTU2",
  "C-CDA": "C-CDA XML",
};

function Archive({ data, load, reset }) {
  const [format, select] = useState("CSV"),
    [file, pick] = useState(null),
    [warning, warn] = useState(""),
    [reading, read] = useState(false);
  const input = useRef();
  function clear() {
    warn("");
    pick(null);
    input.current.value = "";
    reset();
  }
  function submit() {
    if (!file) return;
    const reader = new FileReader();
    read(true);
    reader.onerror = () => {
      read(false);
      warn("Cannot read the archive.");
    };
    reader.onload = () => {
      read(false);
      load({ content: reader.result.split(",")[1], format });
    };
    reader.readAsDataURL(file);
  }
  return (
    <section class="panel">
      <h3>
        <FileArchive />
        Dataset workspace
      </h3>
      <div class="safe-upload">
        <div>
          <label>
            Source format
            <select
              disabled={reading}
              value={format}
              onChange={(e) => {
                select(e.target.value);
                clear();
              }}
            >
              {Object.entries(formats).map(([v, name]) => (
                <option value={v}>{name}</option>
              ))}
            </select>
          </label>
          <input
            type="file"
            hidden
            ref={input}
            aria-label="Synthea ZIP"
            accept=".zip"
            onChange={(e) => {
              const f = e.target.files[0];
              clear();
              if (!f) return;
              if (!/\.zip$/i.test(f.name) || f.size > 24 * 1024 ** 2 || !f.size)
                warn("Choose a non-empty ZIP up to 24 MiB.");
              else pick(f);
            }}
          />
          <button
            class="drop"
            disabled={reading}
            onClick={() => input.current.click()}
          >
            <FileArchive size={34} />
            <strong>
              {file
                ? "ZIP selected · " + bytes(file.size)
                : "Choose Synthea archive"}
            </strong>
            One ZIP · up to 24 MiB
          </button>
          {warning && <p role="alert">{warning}</p>}
          <div class="actions">
            <button
              class="primary"
              disabled={reading || !file}
              onClick={submit}
            >
              {reading ? "Reading…" : "Inspect archive"}
              <ArrowRight />
            </button>
            {data.safeLocal.includes(format) && (
              <button
                disabled={reading}
                class="secondary"
                onClick={() => load({ local: true, format })}
              >
                Open local {format}
              </button>
            )}
          </div>
        </div>
        <div class="safe-guide">
          <div class="kicker">Theme 1 · Synthetic data</div>
          <h2>One patient per row</h2>
          <p>
            Inspect a single archive in isolation. SAFE extracts a bounded
            patient table for Privacy analysis. Identifiers become presence
            flags and are removed on release.
          </p>
          <p>
            Bundle links and CSV keys are checked within this source. The
            original archive stays unchanged. No automatic cross-format
            matching.
          </p>
          <small>
            Processing runs on the Streamlit host. Use only authorised Synthea
            samples. Archive names and raw identities stay out of reports.
          </small>
        </div>
      </div>
    </section>
  );
}

function Inventory({ source: s }) {
  const pairs = Object.entries(s.inventory);
  const max = Math.max(...pairs.map((p) => p[1]), 1);
  return (
    <>
      <Strip
        items={[
          ["Format", s.format],
          ["ZIP members", s.members],
          [
            s.format === "CSV"
              ? "Data rows"
              : s.format === "C-CDA"
                ? "Documents"
                : "Resources",
            num(s.records),
          ],
          ["Patients", s.patients],
          ["ZIP size", bytes(s.bytes)],
        ]}
      />
      {Object.entries(s.issues).map(([k, n]) => (
        <Notice>
          {k} · {num(n)}
        </Notice>
      ))}
      <div class="safe-pair">
        <section class="panel">
          <h3>
            <Layers3 />
            {s.format === "C-CDA"
              ? "Clinical sections"
              : s.format === "CSV"
                ? "Source tables"
                : "Resource inventory"}
          </h3>
          <div class="safe-bars">
            {pairs
              .sort((a, b) => b[1] - a[1])
              .map(([k, n]) => (
                <div>
                  <span>{k}</span>
                  <progress max={max} value={n} />
                  <strong>{num(n)}</strong>
                </div>
              ))}
          </div>
        </section>
        <section class="panel">
          <h3>
            <ShieldCheck />
            Source relationships
          </h3>
          <div class="padded">
            <strong class="green">
              {Object.keys(s.issues).length
                ? "Processed with exclusions"
                : "Ingestion complete"}
            </strong>
            <p>
              Counts refer to this archive only. External and unsupported
              references are excluded from release.
            </p>
            {Object.entries(s.links).map(([k, v]) => (
              <div class="safe-count">
                {k}
                <strong>{num(v)}</strong>
              </div>
            ))}
            <details>
              <summary>Source metadata</summary>
              {Object.entries(s.metadata).map(([k, v]) => (
                <div class="safe-count">
                  {k}
                  <strong>{num(v)}</strong>
                </div>
              ))}
            </details>
            <small>SHA-256 · {s.digest}</small>
          </div>
        </section>
      </div>
    </>
  );
}

function Profile({ info, source }) {
  return (
    <>
      <section class="panel">
        <h3>
          <Table2 />
          Patient projection · {info.rows} rows
        </h3>
        <div class="caption">
          {info.missing} missing cells · {info.duplicates} duplicate projected
          rows. Presence flags cannot distinguish identities. Suggestions use
          field names, patterns and format-specific rules. Confidence is
          qualitative.
        </div>
        <Grid
          head={[
            "Field",
            "Type",
            "Missing",
            "Distinct",
            "Suggested role",
            "Confidence",
            "Reason",
          ]}
          rows={info.columns.map((c) => [
            c.name,
            c.type,
            c.missing,
            c.distinct,
            c.role,
            c.confidence,
            c.reason,
          ])}
        />
      </section>
      {source.schema.length > 0 && (
        <details class="panel">
          <summary>CSV schema · all tables</summary>
          <Grid
            head={[
              "Table",
              "Field",
              "Sample type",
              "Missing",
              "Role",
              "Confidence",
              "Rule",
            ]}
            rows={source.schema}
          />
          <div class="caption">
            Types and pattern checks sample the first 500 rows. Missingness
            covers each entire table. Unknown fields stay outside the
            projection.
          </div>
        </details>
      )}
      <Notice>
        Counts describe linked records, not confirmed disease. The first
        condition is the first available SNOMED CT code in source order. C-CDA
        counts use supported section entries. These measures can differ by
        format.
      </Notice>
    </>
  );
}

function Histogram({ m, title }) {
  if (!m) return <Notice>{title} · No applicable equivalence classes.</Notice>;
  return (
    <section class="panel">
      <h3>
        <ChartNoAxesColumn />
        {title} · Class sizes
      </h3>
      <div class="safe-bars">
        {m.histogram.map(([size, count]) => (
          <div>
            <span>{size} per group</span>
            <progress max={m.groups} value={count} />
            <strong>
              {count} {count === 1 ? "group" : "groups"}
            </strong>
          </div>
        ))}
      </div>
    </section>
  );
}
function Risk({ risk: m, plan }) {
  return (
    <>
      <Strip
        items={[
          ["Minimum k", num(m?.minimum)],
          ["Classes", num(m?.groups)],
          ["Small classes", num(m?.small)],
          ["Below k", num(m?.below)],
          ["Meeting target", pct(m?.coverage)],
        ]}
      />
      <Notice>
        Target k = {plan.k}. Small groups may enable linkage. Even large groups
        can disclose a shared condition. Missing or constant attributes and a
        single class limit interpretation. Review the field choices under
        Anonymisation.
      </Notice>
      <div class="safe-pair">
        <Histogram m={m} title="Source" />
        <section class="panel">
          <h3>
            <ShieldCheck />
            Sensitive attributes
          </h3>
          {m?.attributes.length ? (
            <Grid
              head={["Attribute", "Min distinct l", "Max categorical t"]}
              rows={m.attributes.map((a) => [a.name, num(a.l), tv(a.t)])}
            />
          ) : (
            <p class="caption">
              Select grouping and sensitive fields to assess diversity.
            </p>
          )}
          <div class="caption">
            Distinct l counts nonmissing values. Categorical t uses total
            variation including missing values. A dash indicates insufficient or
            inapplicable data. Neither is an estimate of clinical risk.
          </div>
          <RiskRows metrics={m} stage="Before" />
        </section>
      </div>
    </>
  );
}
function Utility({ r }) {
  const u = r.utility;
  return (
    <>
      <div class="safe-pair">
        <Histogram m={r.before} title="Source" />
        <Histogram m={r.after} title="Release" />
      </div>
      <section class="panel">
        <h3>Generalisation and category preservation</h3>
        <div class="caption">
          {num(u.generalisedCells)} of {num(u.eligibleCells)} observed cells
          selected for generalisation changed before masking and suppression ·{" "}
          {pct(u.generalised)}. Category preservation measures the share of
          original observed categories still present under the same label. For
          grouped counts, midpoint error is the average absolute difference
          between each observed count and the midpoint of its integer range
          before masking or suppression.
        </div>
        <Grid
          head={[
            "Field",
            "Observed categories preserved",
            "Numeric precision",
            "Midpoint error (events)",
          ]}
          rows={u.fields.map((f) => [
            f.name,
            pct(f.preserved),
            f.before.type === "Numeric"
              ? f.after.type === "Numeric"
                ? "Numeric values"
                : "Original precision lost"
              : "—",
            num(f.midpointMAE),
          ])}
        />
      </section>
    </>
  );
}

function Downloads({ r, source, run, request }) {
  const [review, set] = useState(false);
  const fhir = ["STU3", "DSTU2"].includes(source.format);
  return (
    <section class="panel">
      <h3>
        <Download />
        Export centre
      </h3>
      <div class="padded">
        <strong>
          {r.plan.pseudonym ? "Pseudonymised" : "Transformed"} ·{" "}
          {num(r.remaining)} patients
        </strong>
        <p>
          The CSV contains the reviewed projection. The PDF and metadata contain
          aggregate results. Download metadata last to include generated file
          checksums.
        </p>
        {fhir && (
          <Notice>
            FHIR {source.format} collection export requires stable tokens. It
            includes only supported Patient fields and the first retained coded
            Condition. Counts, bands, postal prefixes, narrative and other
            resources are omitted. Assess the subset separately before sharing.
          </Notice>
        )}
        <Notice>
          These results cannot guarantee anonymity. Inspect rare diagnoses,
          precise dates and small groups. Keep downloads private.
        </Notice>
        <label class="ack">
          <input
            type="checkbox"
            checked={review}
            onChange={(e) => set(e.target.checked)}
          />
          I reviewed the release and residual disclosure risks.
        </label>
        <div class="actions">
          {[
            ["csv", "Patient CSV"],
            ...(fhir ? [["fhir", "FHIR JSON"]] : []),
            ["pdf", "Privacy PDF"],
            ["metadata", "Metadata JSON"],
          ].map(([format, name]) => (
            <button
              class="secondary"
              disabled={
                ["csv", "fhir"].includes(format) &&
                (!review ||
                  !r.remaining ||
                  (format === "fhir" && !r.plan.pseudonym))
              }
              onClick={() =>
                request("safeExport", { format, reviewed: review, run })
              }
            >
              <Download />
              {name}
            </button>
          ))}
        </div>
        <small>Run · {run}</small>
      </div>
    </section>
  );
}
export default function Safe({ data, go, send, busy, error, resetError }) {
  const [step, set] = useState(0),
    [state, receive] = useState(null),
    [plan, configure] = useState(null),
    [draft, preview] = useState(null),
    [run, save] = useState(null),
    [risk, assess] = useState(null);
  const root = useRef();
  function move(i) {
    resetError();
    set(i);
    root.current?.closest("main")?.scrollTo(0, 0);
  }
  function reset() {
    receive(null);
    configure(null);
    preview(null);
    save(null);
    assess(null);
    move(0);
  }
  function load(args) {
    reset();
    send({ action: "safeStart", ...args }, (r) => {
      if (!r.cancelled) {
        receive(r);
        configure(r.plan);
        assess(r.risk);
      }
    });
  }
  function request(action, opts, done) {
    send({ action, dataset: state.source.digest, ...opts }, done);
  }
  function show(i) {
    if (i === 2)
      request("safeAssess", { plan }, (v) => {
        assess(v.risk);
        move(i);
      });
    else move(i);
  }
  function update(p) {
    configure(p);
    preview(null);
    save(null);
    resetError();
  }
  function commit() {
    request("safeCommit", { ticket: draft.ticket }, (r) => {
      save(r.run);
      move(4);
    });
  }
  return (
    <div class="privacy safe" ref={root}>
      <div class="between">
        <div>
          <div class="kicker">Privacy Engine · Theme 1</div>
          <h1>PRAJÑA SAFE</h1>
        </div>
        <button class="secondary" onClick={() => go("Privacy Engine")}>
          <ArrowLeft />
          Table privacy
        </button>
      </div>
      <div class="steps">
        {pages.map((p, i) => (
          <button
            disabled={!!busy || (i > 0 && !state) || (i > 3 && !run)}
            aria-current={step === i ? "step" : undefined}
            onClick={() => show(i)}
          >
            <b>{i < step ? <Check /> : i + 1}</b>
            {p}
          </button>
        ))}
      </div>
      {error && (
        <div class="safe-error" role="alert">
          {error}
        </div>
      )}
      {step === 0 &&
        (!state ? (
          <Archive data={data} load={load} reset={reset} />
        ) : (
          <>
            <div class="between">
              <strong>
                {formats[state.source.format]} · Patient-level analysis
              </strong>
              <button
                class="link"
                onClick={() => send({ action: "safeCancel" }, reset)}
              >
                Clear session and select another archive
              </button>
            </div>
            {state.restored && (
              <Notice>
                Restored the last confirmed rules for this exact archive.
                Recalculate before exporting.
              </Notice>
            )}
            <Inventory source={state.source} />
          </>
        ))}
      {step === 1 && <Profile info={state.profile} source={state.source} />}
      {step === 2 && <Risk risk={risk} plan={plan} />}
      {step === 3 &&
        (!draft ? (
          <Configure
            safe
            profile={state.profile}
            plan={plan}
            update={update}
            busy={busy}
            submit={() =>
              request("safePreview", { plan }, (v) => {
                preview(v);
                move(3);
              })
            }
          />
        ) : (
          <>
            <div class="between">
              <strong>
                Release preview · {draft.result.remaining} patients
              </strong>
              <button
                class="secondary"
                onClick={() => {
                  preview(null);
                  move(3);
                }}
              >
                Edit rules
              </button>
            </div>
            <Assessment r={draft.result} p={state.profile} />
            {!run && (
              <button class="primary" onClick={commit}>
                Execute transformation
                <ArrowRight />
              </button>
            )}
          </>
        ))}
      {step === 4 && (
        <>
          <Utility r={draft.result} />
          <Assessment r={draft.result} p={state.profile} />
        </>
      )}
      {step === 5 && (
        <Downloads
          r={draft.result}
          source={state.source}
          run={run}
          request={request}
        />
      )}
      {state && (
        <div class="between">
          <div>
            {step > 0 && (
              <button class="link" onClick={() => show(step - 1)}>
                <ArrowLeft />
                {pages[step - 1]}
              </button>
            )}
          </div>
          {step < 5 && (step !== 3 || run) && (
            <button class="primary" onClick={() => show(step + 1)}>
              {pages[step + 1]}
              <ArrowRight />
            </button>
          )}
        </div>
      )}
    </div>
  );
}
