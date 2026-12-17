"""Streamlit command adapter. Only a completed index becomes visible to search."""

from prajna.validation import Invalid

from . import knowledge, notes


def handle(store, command, session):
    action = command["action"]
    job = session.pop("pending_index", None)
    if action == "cancelIndex":
        return {"cancelled": True}
    if action == "indexReference":
        job = knowledge.prepare(store, command)
        session["pending_index"] = job
        return {"indexed": 0, "total": len(job["chunks"])}
    if action == "indexNext":
        if not job:
            raise Invalid("Indexing session expired. Select the PDF again.")
        result = knowledge.index_batch(store, job, defer_commit=True)
        if "indexed" in result:
            session["pending_index"] = job
        return result
    if action == "askLibrary":
        return knowledge.search(store, command.get("question"))
    if action == "removeReference":
        return knowledge.remove(store, command.get("id"))
    if action in ("analyseNote", "saveReview"):
        return notes.note_request(store, command)
    raise Invalid("Unknown clinical command.")
