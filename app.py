"""Streamlit entry point for the local, single-user PRAJÑA workspace."""

import base64
import os
import sqlite3
from pathlib import Path

import streamlit as st

from prajna.clinical import documents, model, notes, service
from prajna.privacy.safe import service as safe
from prajna.privacy.service import privacy_request
from prajna.refinery import service as refinery
from prajna.refinery.harmonise import UNITS
from prajna.store import Store
from prajna.understand import service as understand
from prajna.validation import Invalid
from prajna.vision import model as vision_model
from prajna.vision import service as vision
from prajna.vision.images import MODALITIES

ROOT = Path(__file__).resolve().parent
DB = Path(os.getenv("PRAJNA_DB", ROOT / ".data" / "workspace.sqlite3"))
st.set_page_config(page_title="PRAJÑA AI · Medical intelligence", layout="wide")
st.html("""
<style>
@font-face{font-family:InterLocal;src:url('./app/static/inter.woff2') format('woff2');font-weight:100 900}
@font-face{font-family:Deva;src:url('./app/static/devanagari.woff2') format('woff2')}
[data-testid="stHeader"],[data-testid="stElementToolbar"]{display:none}
[data-testid="stMainBlockContainer"]{padding:0;max-width:none}
[data-testid="stMain"] {overflow:hidden}
[data-testid="stVerticalBlock"]{gap:0}
</style>
""")


def handle_command():
    command = st.session_state.workspace.command
    reply = {"token": command.get("token") if isinstance(command, dict) else None}
    try:
        action = command.get("action") if isinstance(command, dict) else None
        # Only keep unfinished downloads in this browser session. Each frame stays
        # below the Streamlit message limit even for wide JSON exports.
        remainder = st.session_state.pop("download", None)
        if action == "understand":
            reply["understand"] = understand.handle(command)
        elif action in (
            "safeStart",
            "safeNext",
            "safeCancel",
            "safeAssess",
            "safePreview",
            "safeCommit",
        ):
            reply["safe"] = safe.handle(Store(DB), command, st.session_state)
        elif action in (
            "refOpen",
            "refApply",
            "refPreview",
            "refTransfer",
            "refOutliers",
            "refReference",
        ):
            reply["refinery"] = refinery.handle(Store(DB), command, st.session_state)
        elif action in ("visionPrepare", "visionRun", "visionMap", "visionSearch"):
            reply["vision"] = vision.handle(Store(DB), command, st.session_state)
        elif action in (
            "analyseNote",
            "saveReview",
            "indexReference",
            "indexNext",
            "cancelIndex",
            "askLibrary",
            "removeReference",
        ):
            reply["clinical"] = service.handle(Store(DB), command, st.session_state)
        elif action in ("profile", "protect"):
            reply["privacy"] = privacy_request(Store(DB), command)
        elif action in ("exportPrivacy", "morePrivacy", "refExport", "safeExport"):
            if action == "safeExport":
                payload = safe.handle(Store(DB), command, st.session_state)
                offset = 0
            elif action == "refExport":
                payload = refinery.handle(Store(DB), command, st.session_state)
                offset = 0
            elif action == "exportPrivacy":
                payload = privacy_request(Store(DB), command)
                offset = 0
            elif remainder:
                payload, offset = remainder
            else:
                raise Invalid("The download expired. Start again.")
            end = offset + 3 * 1024**2
            reply["chunk"] = base64.b64encode(payload[offset:end]).decode()
            reply["more"] = end < len(payload)
            if reply["more"]:
                st.session_state.download = (payload, end)
        else:
            reply["id"] = Store(DB).execute(command)
    except Invalid as error:
        reply["error"] = str(error)
    except (OSError, sqlite3.Error, ValueError):
        reply["error"] = "Could not save. Check local storage and retry."
    except Exception:  # noqa: BLE001 - never send data-bearing library exceptions to Streamlit logs
        reply["error"] = "Processing failed. Review the file and settings, then retry."
    st.session_state.reply = reply


try:
    data = Store(DB).snapshot()
except (OSError, sqlite3.Error, ValueError):
    st.error(
        "Workspace unavailable. Check database permissions and free disk space, then reload."
    )
    st.stop()

workspace = st.components.v2.component(
    "prajna_workspace",
    js=(ROOT / "ui/workspace.js").read_text(),
    css=(ROOT / "ui/style.css").read_text()
    + (ROOT / "ui/privacy.css").read_text()
    + (ROOT / "ui/safe.css").read_text()
    + (ROOT / "ui/clinical.css").read_text()
    + (ROOT / "ui/understand.css").read_text()
    + (ROOT / "ui/vision.css").read_text()
    + (ROOT / "ui/refinery.css").read_text(),
)
workspace(
    key="workspace",
    on_command_change=handle_command,
    data={
        **data,
        "safeLocal": safe.available(),
        "units": list(UNITS),
        "vision": {
            **vision_model.metadata(),
            "installed": vision_model.WEIGHTS.is_file(),
            "modalities": list(MODALITIES),
        },
        "clinical": {
            "categories": list(notes.TERMS),
            "assertions": notes.ASSERTIONS,
            "model": model.installed(),
            "ocr": documents.ocr_available(),
        },
        "reply": st.session_state.get("reply"),
        "refineryDemo": (ROOT / "samples/refinery-demo.csv").read_text(),
        "privacyDemo": (ROOT / "samples/privacy-demo.csv").read_text(),
        "sample": (ROOT / "samples/synthetic.csv").read_text(),
    },
)
