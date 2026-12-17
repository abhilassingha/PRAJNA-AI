import { useState, useRef, useEffect } from "preact/hooks";
import {
  BookOpen,
  FileText,
  FileUp,
  Search,
  Trash2,
  Quote,
  Library,
  ScanText,
} from "lucide-preact";
import { Empty, date } from "./dashboard";

function Evidence({ value, radiology }) {
  const { answer, message, hits } = value;
  return (
    <div class="evidence">
      <h3>
        <Quote />
        Evidence and citations
      </h3>
      {message && (
        <div class="caution">
          {message}{" "}
          {hits.length > 0 &&
            "The related passages below may be useful for manual review."}
        </div>
      )}
      {hits.map((h, i) => (
        <article class={answer === i ? "best" : ""}>
          <div class="between">
            <b>{answer === i ? "Answer excerpt" : "Related passage"}</b>
            <small>Cosine similarity {h.score.toFixed(3)}</small>
          </div>
          <blockquote>{answer === i ? h.excerpt : h.passage}</blockquote>
          {answer === i && h.excerpt !== h.passage && (
            <details>
              <summary>Show surrounding passage</summary>
              <blockquote>{h.passage}</blockquote>
            </details>
          )}
          {h.shortened && <small>Excerpt shortened</small>}
          <div class="citation">
            <BookOpen size={16} />
            <strong>{h.title}</strong> · PDF page {h.page}
            {h.ocr ? " · OCR" : ""}
          </div>
          <small>
            {[h.filename, h.chapter, h.section].filter(Boolean).join(" · ")}
            {radiology &&
              !h.chapter &&
              !h.section &&
              " · Chapter or section unavailable"}
          </small>
        </article>
      ))}
      <div class="caption">
        Excerpts come directly from extracted text. Page numbers start at 1 in
        the PDF. Check the original, especially OCR. Similarity measures
        relevance only.
      </div>
    </div>
  );
}

export default function Knowledge({
  data,
  send,
  resetError,
  radiology = false,
  suggestion,
  onResult,
}) {
  const [question, ask] = useState("");
  const [value, setValue] = useState(null);
  function set(next) {
    setValue(next);
    onResult?.(next ? { question, ...next } : null);
  }
  useEffect(() => {
    if (suggestion) {
      ask(suggestion.text);
      set(null);
    }
  }, [suggestion]);
  const [file, choose] = useState(null);
  const [problem, warn] = useState("");
  const [reading, read] = useState(false);
  const [confirm, confirmDelete] = useState("");
  const picker = useRef(),
    form = useRef();
  const ready = data.clinical.model,
    docs = data.documents;
  function select(f) {
    resetError();
    warn("");
    choose(null);
    form.current.elements.namedItem("authorised").checked = false;
    if (!f) return;
    if (!/\.pdf$/i.test(f.name) || !f.size || f.size > 30 * 1024 ** 2) {
      warn("Choose a non-empty PDF up to 30 MiB.");
      return;
    }
    choose(f);
  }
  function upload(e) {
    e.preventDefault();
    if (!file) return;
    const fields = new FormData(form.current);
    const reader = new FileReader();
    read(true);
    reader.onerror = () => {
      read(false);
      warn("Could not read this PDF. Select it again.");
    };
    reader.onload = () => {
      read(false);
      send(
        {
          action: "indexReference",
          content: reader.result.split(",")[1],
          file: file.name,
          title: fields.get("title").trim(),
          ocr: fields.has("ocr"),
          authorised: fields.has("authorised"),
        },
        () => {
          form.current.reset();
          choose(null);
          set(null);
        },
      );
    };
    reader.readAsDataURL(file);
  }
  return (
    <>
      <div class="library-grid">
        <div>
          <section class="panel">
            <h3>
              <Search />
              {radiology
                ? "Radiology Knowledge search"
                : "Medical question search"}
            </h3>
            {radiology && (
              <div class="caption">
                PRAJÑA Knowledge · Shared library. Textbook excerpts provide
                context and cannot confirm a finding in this image.
                {!docs.some((d) => d.ready) && (
                  <strong>
                    {" "}
                    No indexed evidence is available. Add an authorised PDF
                    below.
                  </strong>
                )}
                {!ready && (
                  <strong>
                    {" "}
                    MiniLM missing. Install the pinned dependencies to search.
                  </strong>
                )}
              </div>
            )}
            <form
              class="ask"
              onSubmit={(e) => {
                e.preventDefault();
                set(null);
                send(
                  {
                    action: radiology ? "visionSearch" : "askLibrary",
                    question,
                  },
                  set,
                );
              }}
            >
              <input
                aria-label="Medical question"
                required
                maxLength={600}
                placeholder="Ask a question about your references…"
                value={question}
                onInput={(e) => {
                  ask(e.target.value);
                  set(null);
                  resetError();
                }}
              />
              <button
                class="primary"
                disabled={
                  !ready || !question.trim() || !docs.some((d) => d.ready)
                }
              >
                <Search />
                Search
              </button>
            </form>
            {value ? (
              <Evidence value={value} radiology={radiology} />
            ) : (
              <div class="caption">
                {radiology
                  ? "Choose a score to fill the question or ask about a sign, modality or anatomical landmark."
                  : "Searches the shared local library. Answers are source excerpts with page references. No generated medical advice."}
              </div>
            )}
          </section>
          <section class="panel space">
            <h3>
              <Library />
              Reference library{" "}
              <small>
                {docs.length} {docs.length === 1 ? "document" : "documents"}
              </small>
            </h3>
            {!docs.length ? (
              <Empty icon={BookOpen} title="Your library is empty">
                Index an authorised PDF to search its passages.
              </Empty>
            ) : (
              docs.map((d) => (
                <div class="row">
                  <FileText class="gold" />
                  <div>
                    <strong>{d.title}</strong>
                    <small>
                      {d.filename} · {d.pages}{" "}
                      {d.pages === 1 ? "page" : "pages"} · {d.chunks}{" "}
                      {d.chunks === 1 ? "passage" : "passages"} ·{" "}
                      {date(d.created)}
                    </small>
                    <small>
                      {d.ready
                        ? "Indexed"
                        : "Version changed. Remove and re-index."}{" "}
                      · {d.scanned} OCR pages · {d.skipped} blank or unreadable
                      pages
                    </small>
                    {confirm === d.id && (
                      <div class="remove-ref">
                        Delete the extracted text and index?{" "}
                        <button class="link" onClick={() => confirmDelete("")}>
                          Cancel
                        </button>
                        <button
                          class="link danger"
                          onClick={() =>
                            send(
                              { action: "removeReference", id: d.id },
                              () => {
                                set(null);
                                confirmDelete("");
                              },
                            )
                          }
                        >
                          Remove reference
                        </button>
                      </div>
                    )}
                  </div>
                  <button
                    class="icon danger"
                    aria-label={"Delete " + d.title}
                    onClick={() => confirmDelete(d.id)}
                  >
                    <Trash2 />
                  </button>
                </div>
              ))
            )}
          </section>
        </div>
        <section class="panel">
          <h3>
            <FileUp />
            Upload and index
          </h3>
          <form class="padded indexer" onSubmit={upload} ref={form}>
            <input
              hidden
              ref={picker}
              type="file"
              accept=".pdf"
              onChange={(e) => select(e.target.files[0])}
            />
            <button
              type="button"
              class="drop"
              onClick={() => picker.current.click()}
              onDrop={(e) => {
                e.preventDefault();
                select(e.dataTransfer.files[0]);
              }}
              onDragOver={(e) => e.preventDefault()}
            >
              <FileText size={28} />
              <strong>{file?.name || "Choose or drop a PDF"}</strong>Up to 30
              MiB · 1,000 pages
            </button>
            <label>
              Document title
              <input
                name="title"
                maxLength={300}
                placeholder="Use PDF title or filename"
              />
            </label>
            <label class="check">
              <input type="checkbox" name="ocr" disabled={!data.clinical.ocr} />
              <ScanText size={16} />
              English OCR for scans {data.clinical.ocr ? "" : "(unavailable)"}
            </label>
            <label class="check">
              <input type="checkbox" name="authorised" required />I have
              permission to store and index this reference.
            </label>
            {problem && <p role="alert">{problem}</p>}
            <button class="primary" disabled={!file || !ready || reading}>
              {reading ? "Reading file…" : "Index document"}
            </button>
            <small>
              Extracted text and embeddings stay on this host. Scanned pages
              take longer. Skip confidential material.
            </small>
          </form>
        </section>
      </div>
    </>
  );
}
