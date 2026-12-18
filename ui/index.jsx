import Safe from "./safe";
import Refinery, { ResearchReports } from "./refinery";
import Vision from "./vision";
import Clinical from "./clinical";
import { Privacy, Reports, finishDownload } from "./privacy";
import { render } from "preact";
import { useState, useEffect, useLayoutEffect, useRef } from "preact/hooks";
import {
  Search,
  ChevronDown,
  Sun,
  Moon,
  Menu,
  X,
  Database,
  LoaderCircle,
  ArrowRight,
  CheckCircle2,
  LockKeyhole,
  RefreshCw,
  HardDrive,
} from "lucide-preact";
import { groups, pages, Logo } from "./catalog";
import Dashboard, { System, Empty, bytes } from "./dashboard";
import { Projects, Import, NameInput } from "./projects";

function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
    ref.current.querySelector("input")?.focus();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <div class="between">
        <h2>{title}</h2>
        <button class="icon" onClick={close} aria-label="Close">
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

function SearchBox({ data, go }) {
  const [query, set] = useState("");
  const results = [
    ...pages.map((p) => [p.name, "Navigation", p.name]),
    ...data.projects.map((p) => [p.name, "Project", "Workspaces", p.id]),
    ...data.datasets.map((d) => [
      d.name,
      data.projects.find((p) => p.id === d.project)?.name,
      "Workspaces",
      d.project,
    ]),
  ]
    .filter(([name]) => name.toLowerCase().includes(query.toLowerCase().trim()))
    .slice(0, 30);
  return (
    <>
      <input
        autoFocus
        placeholder="Search projects, datasets, pages…"
        aria-label="Search"
        value={query}
        onInput={(e) => set(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && results.length) go(...results[0].slice(2));
        }}
      />
      <div class="results">
        {results.map(([name, type, page, id]) => (
          <button class="row" onClick={() => go(page, id)}>
            <div>{name}</div>
            <small>{type}</small>
            <ArrowRight />
          </button>
        ))}
        {!results.length && <Empty icon={Search} title="No matches" />}
      </div>
    </>
  );
}

function Module({ page, data, go }) {
  const {
    icon: Icon,
    formats,
    milestone,
    tone,
    name,
    description,
  } = pages.find((p) => p.name === page);
  const eligible = data.datasets.filter((d) => formats?.includes(d.kind));
  return (
    <>
      <h1>{name}</h1>
      <p>{description}</p>
      <section class={"panel padded " + tone}>
        <Empty icon={Icon} title={"Planned · Milestone " + (milestone || 6)}>
          No runs yet. This engine is not available for analysis.
        </Empty>
      </section>
      {formats && (
        <section class="panel space">
          <h3>
            <Database />
            Matching file types · {formats.join(", ")}
          </h3>
          {eligible.map((d) => (
            <button class="row" onClick={() => go("Workspaces", d.project)}>
              <div>{d.name}</div>
              <small>{d.kind}</small>
              <ArrowRight />
            </button>
          ))}
          <button class="row gold" onClick={() => go("Data Import")}>
            Import data <ArrowRight />
          </button>
        </section>
      )}
    </>
  );
}

function App({ data, trigger }) {
  const [page, setPage] = useState("Overview");
  const [selected, select] = useState(null);
  const [modal, show] = useState("");
  const [deleting, remove] = useState(null);
  const [drawer, toggle] = useState(false);
  const [light, theme] = useState(
    () => localStorage.getItem("prajna.theme") === "light",
  );
  const [toast, notify] = useState("");
  const [busy, pending] = useState(null);
  const [error, fail] = useState("");
  const main = useRef();
  const searchRequested = useRef(false);
  const cancelIndex = useRef(false);
  const switchTheme = () => {
    theme(!light);
    localStorage.setItem("prajna.theme", light ? "dark" : "light");
  };
  function open(value) {
    if (!busy) {
      show(value);
      fail("");
      toggle(false);
    }
  }
  function go(name, id = null) {
    setPage(name);
    select(id);
    show("");
    fail("");
    toggle(false);
    main.current.scrollTop = 0;
  }
  function send(command, complete) {
    if (busy) return;
    cancelIndex.current = false;
    const token = Date.now() + "-" + Math.random();
    pending({
      token,
      action: command.action,
      complete,
      format: command.format,
      safe: command.action === "safeExport",
      refinery: command.action === "refExport",
      chunks: [],
    });
    fail("");
    trigger("command", { ...command, token });
  }
  useLayoutEffect(() => {
    // The dataset selector appears before profiling completes. Preserve a shortcut
    // pressed in that interval without navigating away from the pending request.
    if (!busy && searchRequested.current) {
      searchRequested.current = false;
      open("Search workspace");
    }
    function hotkey(e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (busy?.action === "profile") searchRequested.current = true;
        else open("Search workspace");
      }
      if (e.key === "Escape") {
        searchRequested.current = false;
        toggle(false);
      }
    }
    window.addEventListener("keydown", hotkey);
    return () => window.removeEventListener("keydown", hotkey);
  }, [busy]);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => notify(""), 3400);
    return () => clearTimeout(timer);
  }, [toast]);
  useEffect(() => {
    const r = data.reply;
    if (!busy || r?.token !== busy.token) return;
    pending(null);
    if (r.error) {
      fail(r.error);
      return;
    }
    const { action } = busy;
    if (r.chunk) {
      const chunks = [
        ...busy.chunks,
        Uint8Array.from(atob(r.chunk), (c) => c.charCodeAt(0)),
      ];
      if (r.more) {
        const token = Date.now() + "-" + Math.random();
        pending({ ...busy, chunks, token });
        trigger("command", { action: "morePrivacy", token });
      } else if (busy.safe) {
        finishDownload(
          chunks,
          ["csv", "pdf"].includes(busy.format) ? busy.format : "json",
          "prajna-safe-" + busy.format,
        );
      } else if (busy.refinery) {
        const ext = ["clean-csv", "train", "test"].includes(busy.format)
          ? "csv"
          : "json";
        finishDownload(chunks, ext, "prajna-refinery-" + busy.format);
      } else finishDownload(chunks, busy.format);
      return;
    }
    if (r.safe) {
      if (r.safe.progress) {
        const token = Date.now() + "-" + Math.random();
        pending({ ...busy, token, reading: r.safe.progress });
        trigger("command", {
          action: cancelIndex.current ? "safeCancel" : "safeNext",
          token,
        });
      } else busy.complete?.(r.safe);
      return;
    }
    if (r.refinery) {
      busy.complete?.(r.refinery);
      if (action === "refApply") notify("Step saved · original preserved");
      if (action === "refTransfer") notify("Research snapshot created");
      return;
    }
    if (r.understand) {
      busy.complete?.(r.understand);
      return;
    }
    if (r.vision) {
      busy.complete?.(r.vision);
      return;
    }
    if (r.clinical) {
      if (r.clinical.indexed != null) {
        const token = Date.now() + "-" + Math.random();
        const cancelling = cancelIndex.current;
        pending({ ...busy, token, progress: r.clinical, cancelling });
        trigger("command", {
          action: cancelling ? "cancelIndex" : "indexNext",
          token,
        });
      } else if (r.clinical.cancelled) {
        notify("Indexing cancelled");
      } else {
        busy.complete?.(r.clinical);
        if (r.clinical.document) notify("Reference indexed");
        if (r.clinical.deleted) notify("Reference removed");
        if (action === "saveReview")
          notify(r.clinical.saved ? "Review saved" : "Review applied");
      }
      return;
    }
    if (r.privacy) {
      busy.complete(r.privacy);
      if (action === "protect") notify("Privacy assessment saved");
      return;
    }
    if (action === "create" || action === "upload") go("Workspaces", r.id);
    if (action === "deleteProject") go("Workspaces");
    show("");
    notify(
      {
        create: "Project created",
        upload: "Dataset validated and imported",
        deleteFile: "Dataset deleted",
        deleteProject: "Project deleted",
        refresh: "Workspace refreshed",
      }[action],
    );
  }, [data.reply]);
  const actions = {
    resetError: () => fail(""),
    data,
    go,
    selected,
    busy,
    send,
    error,
    create: () => open("New project"),
    remove: (item, action) => {
      remove({ ...item, action });
      open("Confirm deletion");
    },
  };
  const ThemeIcon = light ? Moon : Sun;
  return (
    <div class={"shell " + (light ? "light" : "")}>
      {drawer && (
        <button
          class="scrim"
          aria-label="Close menu"
          onClick={() => toggle(false)}
        />
      )}
      <aside class={"sidebar " + (drawer ? "shown" : "")}>
        <Logo />
        <nav>
          {groups.map(([group, ...items]) => (
            <div>
              <div class="group">{group}</div>
              {items.map(({ name, icon: Icon }) => (
                <button
                  aria-current={page === name ? "page" : undefined}
                  onClick={() => go(name)}
                >
                  <Icon />
                  {name}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <button class="storage" onClick={() => open("System status")}>
          <HardDrive />
          <div>
            Local storage<small>{bytes(data.free)} available</small>
          </div>
        </button>
      </aside>
      <div class="content">
        <header>
          <button
            class="icon hamburger"
            aria-label="Menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <Logo />
          <button
            class="search"
            onClick={() => open("Search workspace")}
            aria-label="Search workspace"
          >
            <Search />
            <span>Search workspace…</span>
            <kbd>⌘ K</kbd>
          </button>
          <button
            class="online"
            onClick={() => open("System status")}
            aria-label="System status"
          >
            <i /> <span>System online</span>
          </button>
          <button class="icon" aria-label="Switch theme" onClick={switchTheme}>
            <ThemeIcon size={20} />
          </button>
          <button
            class="user"
            onClick={() => open("Local workspace")}
            aria-label="Workspace menu"
          >
            <b>LW</b>
            <span>Local workspace</span>
            <ChevronDown size={15} />
          </button>
        </header>
        <main ref={main}>
          <div
            class={"inner " + (page === "Overview" ? "overview" : "")}
            key={page}
          >
            {page === "Overview" ? (
              <Dashboard {...actions} />
            ) : page === "Workspaces" ? (
              <Projects {...actions} />
            ) : page === "Data Import" ? (
              <Import {...actions} />
            ) : page === "Data Refinery" ? (
              <Refinery
                {...actions}
                key={selected?.report || selected || "refinery"}
              />
            ) : page === "Multimodal Vision" ? (
              <Vision {...actions} key={selected || "vision"} />
            ) : page === "Clinical Intelligence" ? (
              <Clinical {...actions} key={selected || "clinical"} />
            ) : page === "Model Management" ? (
              <>
                <h1>Model Management</h1>
                <p>Local image analysis and reference retrieval · CPU</p>
                <section class="panel padded vision-model">
                  <h3>
                    {data.vision.name} · {data.vision.release}
                  </h3>
                  <p>
                    {data.vision.installed
                      ? "Local weights present. Checksum verified at load time."
                      : "Install with python -m prajna.vision.install"}{" "}
                    Frontal chest X-rays only. Experimental scores.
                  </p>
                  <small>Expected SHA-256 · {data.vision.sha256}</small>
                  <button class="link" onClick={() => go("Multimodal Vision")}>
                    Open PRAJÑA Vision <ArrowRight />
                  </button>
                </section>
                <section class="panel padded">
                  <h3>all-MiniLM-L6-v2</h3>
                  <p>
                    {data.clinical.model
                      ? "Local model files installed. Weights are verified on first use."
                      : "Model files missing. Install the pinned dependencies."}{" "}
                    English sentence embeddings · 384 dimensions · FAISS
                  </p>
                  <p>
                    English OCR{" "}
                    {data.clinical.ocr ? "available" : "unavailable"} · Clinical
                    extraction uses English rules. Answers are source passages.
                    No generative model is used.
                  </p>
                  <button
                    class="link"
                    onClick={() => go("Clinical Intelligence", "library")}
                  >
                    Open PRAJÑA Knowledge <ArrowRight />
                  </button>
                </section>
              </>
            ) : page === "Privacy Engine" ? (
              selected === "safe" ? (
                <Safe {...actions} />
              ) : (
                <Privacy {...actions} key={selected || "privacy"} />
              )
            ) : page === "Reports" ? (
              <>
                <Reports {...actions} />
                <ResearchReports {...actions} />
              </>
            ) : page === "Settings" ? (
              <>
                <h1>Settings</h1>
                <p>Preferences for this browser and local workspace.</p>
                <section class="panel">
                  <button class="row" onClick={switchTheme}>
                    <ThemeIcon />
                    <div>Appearance</div>
                    {light ? "Light" : "Dark"} · Switch theme
                  </button>
                  <button class="row" onClick={() => go("Workspaces")}>
                    <Database />
                    <div>Manage projects and delete files</div>
                    <ArrowRight />
                  </button>
                </section>
                <section class="panel padded space">
                  <h3>
                    <LockKeyhole />
                    Storage and offline use
                  </h3>
                  <p>
                    Local database connected. This dashboard uses bundled assets
                    and no external AI services. MiniLM files are{" "}
                    {data.clinical.model ? "installed" : "missing"}. Offline
                    operation on Mac has not been verified.
                  </p>
                  <p>
                    Single-user prototype. Use synthetic data only. Files are
                    stored unencrypted on the server until deleted. Access to
                    this instance gives access to the same workspace.
                  </p>
                </section>
              </>
            ) : (
              <Module {...{ page, data, go }} />
            )}
            <footer>Research prototype · Synthetic data only</footer>
          </div>
        </main>
      </div>
      {modal && (
        <Modal key={modal} title={modal} close={() => open("")}>
          {modal === "Search workspace" ? (
            <SearchBox {...{ data, go }} />
          ) : modal === "New project" ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send({
                  action: "create",
                  name: e.currentTarget.elements.namedItem("name").value,
                });
              }}
            >
              <NameInput />
              <p>Choose a non-identifying name. Use synthetic data only.</p>
              <button class="primary" disabled={!!busy}>
                Create project
              </button>
            </form>
          ) : modal === "Confirm deletion" ? (
            <>
              <p>
                Permanently delete <strong>{deleting.name}</strong>
                {deleting.action === "deleteProject"
                  ? " and all its files"
                  : ""}
                ? This cannot be undone.
              </p>
              <div class="actions">
                <button class="secondary" onClick={() => open("")}>
                  Cancel
                </button>
                <button
                  class="remove"
                  disabled={!!busy}
                  onClick={() =>
                    send({ action: deleting.action, id: deleting.id })
                  }
                >
                  Delete
                </button>
              </div>
            </>
          ) : modal === "System status" ? (
            <>
              <System data={data} />
              <p>
                Dashboard connected. Local storage is available. MiniLM files
                are {data.clinical.model ? "installed" : "missing"}.
              </p>
              <button
                class="secondary"
                onClick={() => send({ action: "refresh" })}
              >
                <RefreshCw />
                Refresh
              </button>
            </>
          ) : (
            <>
              <p>
                Single-user workspace · {data.projects.length} projects ·{" "}
                {data.datasets.length} datasets
              </p>
              {["Workspaces", "Data Import", "Settings"].map((name) => (
                <button class="row" onClick={() => go(name)}>
                  {name}
                  <ArrowRight />
                </button>
              ))}
            </>
          )}
          {error && <p role="alert">{error}</p>}
          {busy && <LoaderCircle class="spin" />}
        </Modal>
      )}
      {busy && !modal && (
        <div class="loading" role="status">
          <LoaderCircle class="spin" />
          {busy.cancelling ? (
            "Cancelling after this step…"
          ) : busy.reading ? (
            busy.reading
          ) : busy.progress && busy.progress.indexed === busy.progress.total ? (
            "Saving index…"
          ) : busy.progress ? (
            <div>
              Embedding passages · {busy.progress.indexed} of{" "}
              {busy.progress.total}
              <progress
                max={busy.progress.total}
                value={busy.progress.indexed}
              />
            </div>
          ) : (
            {
              safeStart: "Inspecting archive…",
              safeAssess: "Calculating disclosure risk…",
              safePreview: "Validating transformations…",
              safeExport: "Building release…",
              refOpen: "Profiling research table…",
              refPreview: "Computing preview…",
              refExport: "Preparing research download…",
              refOutliers: "Checking distribution…",
              understand: "Processing local cases and figures…",
              visionPrepare: "Validating image and preparing previews…",
              visionRun: "Running local DenseNet-121…",
              visionMap: "Preparing activation map…",
              visionSearch: "Searching PRAJÑA Knowledge…",
              indexReference: "Reading PDF and preparing passages…",
              askLibrary: "Searching local passages…",
              analyseNote: "Extracting mentions…",
              profile: "Profiling dataset…",
              protect: "Assessing privacy…",
              exportPrivacy: "Preparing download…",
            }[busy.action] || "Saving…"
          )}
          {busy.action === "safeStart" && !busy.cancelling && (
            <button
              class="secondary"
              onClick={() => {
                cancelIndex.current = true;
                pending({ ...busy, cancelling: true });
              }}
            >
              Cancel ingestion
            </button>
          )}
          {busy.action === "indexReference" &&
            !busy.cancelling &&
            (!busy.progress || busy.progress.indexed < busy.progress.total) && (
              <button
                class="secondary"
                onClick={() => {
                  cancelIndex.current = true;
                  pending({ ...busy, cancelling: true });
                }}
              >
                Cancel indexing
              </button>
            )}
        </div>
      )}
      {toast && (
        <div class="toast" role="status">
          <CheckCircle2 />
          {toast}
        </div>
      )}
    </div>
  );
}
export default function mount({ parentElement, data, setTriggerValue }) {
  let root = parentElement.querySelector("#workspace");
  if (!root) {
    root = document.createElement("div");
    root.id = "workspace";
    parentElement.appendChild(root);
  }
  render(<App data={data} trigger={setTriggerValue} />, root);
}
