"""Streamlit entry point for the local, single-user PRAJÑA workspace."""

import os
import sqlite3
from pathlib import Path

import streamlit as st

from prajna.store import Store
from prajna.validation import Invalid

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
        reply["id"] = Store(DB).execute(command)
    except Invalid as error:
        reply["error"] = str(error)
    except (OSError, sqlite3.Error, ValueError):
        reply["error"] = "Could not save. Check local storage and retry."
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
    css=(ROOT / "ui/style.css").read_text(),
)
workspace(
    key="workspace",
    on_command_change=handle_command,
    data={
        **data,
        "reply": st.session_state.get("reply"),
        "sample": (ROOT / "samples/synthetic.csv").read_text(),
    },
)
