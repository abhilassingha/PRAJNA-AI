import {
  Database,
  Files,
  Fingerprint,
  Image,
  Gauge,
  ArrowRight,
  FolderPlus,
  Upload,
  Folder,
  Activity,
  FolderOpen,
  CircleCheck,
  HardDrive,
  ChevronRight,
} from "lucide-preact";
import { engines, Contours } from "./catalog";

export function bytes(n) {
  if (n < 1024) return n + " B";
  for (let unit of ["KB", "MB", "GB", "TB"]) {
    n /= 1024;
    if (n < 1024 || unit === "TB") return Number(n.toFixed(1)) + " " + unit;
  }
}
export const date = (value) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export function Empty({ icon: Icon, title, children }) {
  return (
    <div class="empty">
      <Icon size={28} />
      <strong>{title}</strong>
      <div>{children}</div>
    </div>
  );
}
export function ProjectRow({ project: p, datasets, go }) {
  const files = datasets.filter((f) => f.project === p.id);
  return (
    <button class="row" onClick={() => go("Workspaces", p.id)}>
      <Folder class="gold" />
      <div>
        <strong>{p.name}</strong>
        <small>
          {files.length} dataset{files.length === 1 ? "" : "s"} ·{" "}
          {date(p.updated)}
        </small>
      </div>
      <ChevronRight size={16} />
    </button>
  );
}
function Metrics() {
  return (
    <div class="metrics panel">
      {[
        [Database, "Datasets processed", "amber"],
        [Files, "Records analysed", "blue"],
        [Fingerprint, "Identifiers detected", "teal"],
        [Image, "Images processed", "purple"],
        [Gauge, "Data quality score", "amber"],
      ].map(([Icon, name, tone], i) => (
        <div
          class={"metric " + tone}
          title={
            i === 4 ? "No quality checks yet" : "Imports are not engine runs."
          }
        >
          <div>
            <Icon size={18} />
            {name}
          </div>
          <strong>{i === 4 ? "—" : "0"}</strong>
        </div>
      ))}
    </div>
  );
}
export function Health({ data }) {
  const n = data.datasets.length;
  return (
    <section class="panel">
      <h3>
        <CircleCheck />
        Dataset health
      </h3>
      <div class="details">
        <div>
          Passed import validation <b>{n}</b>
        </div>
        <div>
          Quality checks <b>Not run</b>
        </div>
        <div>
          Stored file size{" "}
          <b>{bytes(data.datasets.reduce((sum, x) => sum + x.size, 0))}</b>
        </div>
      </div>
    </section>
  );
}
export function System({ data }) {
  return (
    <section class="panel">
      <h3>
        <HardDrive />
        System resources
      </h3>
      <div class="details">
        <div>
          SQLite database <b class="green">Connected</b>
        </div>
        <div>
          Host disk space{" "}
          <b>
            {bytes(data.free)} free of {bytes(data.total)}
          </b>
        </div>
        <progress
          value={data.total - data.free}
          max={data.total}
          aria-label="Disk space used"
        />
      </div>
    </section>
  );
}
export default function Dashboard({ data, go, create }) {
  const { projects, datasets } = data;
  const events = [
    ...projects.map((p) => ({ ...p, title: "Project created", project: p.id })),
    ...datasets.map((d) => ({ ...d, title: "Dataset imported" })),
  ]
    .sort((a, b) => b.created.localeCompare(a.created))
    .slice(0, 3);
  return (
    <>
      <section class="hero">
        <div class="art">
          <img src="./app/static/neural.png" alt="" />
        </div>
        <div class="intro">
          <div class="kicker">Workspace overview</div>
          <h1>
            Medical intelligence, <em>organised.</em>
          </h1>
          <p>
            Your unified workspace for secure, structured and AI-ready medical
            data.
          </p>
          <div class="actions">
            <button class="primary" onClick={() => go("Data Import")}>
              <Upload />
              Import data
            </button>
            <button class="secondary" onClick={create}>
              <FolderPlus />
              New project
            </button>
          </div>
        </div>
      </section>
      <Metrics />
      <h2>Intelligence engines</h2>
      <div class="engines">
        {engines.map(({ name, icon: Icon, description, tone }, i) => (
          <button class={"panel engine " + tone} onClick={() => go(name)}>
            <Contours index={i} />
            <span class="tile">
              <Icon size={25} />
            </span>
            <strong>{name}</strong>
            <p>{description}</p>
            <div class="foot">
              <span class="status" title="No runs yet">
                Planned
              </span>
              <span>
                Open workspace <ArrowRight size={14} />
              </span>
            </div>
          </button>
        ))}
      </div>
      <div class="pair">
        <section class="panel">
          <h3>
            <Folder />
            Recent projects
            <button class="link" onClick={() => go("Workspaces")}>
              View all <ArrowRight size={15} />
            </button>
          </h3>
          {projects.length ? (
            projects
              .slice(0, 3)
              .map((project) => <ProjectRow {...{ project, datasets, go }} />)
          ) : (
            <Empty icon={FolderOpen} title="No projects yet">
              <button class="link" onClick={create}>
                Create your first project <ArrowRight size={14} />
              </button>
            </Empty>
          )}
        </section>
        <section class="panel">
          <h3>
            <Activity />
            Recent activity
          </h3>
          {events.length ? (
            events.map((e) => (
              <button class="row" onClick={() => go("Workspaces", e.project)}>
                <CircleCheck class="green" />
                <div>
                  <strong>{e.title}</strong>
                  <small>{e.name}</small>
                </div>
                <small>{date(e.created)}</small>
              </button>
            ))
          ) : (
            <Empty icon={Activity} title="No activity yet">
              Project and import activity will appear here.
            </Empty>
          )}
        </section>
        <Health data={data} />
        <System data={data} />
      </div>
    </>
  );
}
