"""Run the SAFE demonstration against all four original Synthea ZIPs on this host.

Run from the repository root with python -m scripts.verify_safe. No snapshots,
credentials, downloaded patient files or test DB are kept after the run.
"""

import csv
import hashlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader

from prajna.privacy.safe.service import ARCHIVES, ROOT, directory


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def exercise(page, fmt, width):
    path = directory() / ARCHIVES[fmt]
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"{fmt} at {width}px", flush=True)
    page.set_viewport_size({"width": width, "height": 940})
    page.get_by_label("Source format").select_option(fmt)
    if fmt == "STU3":
        page.get_by_label("Synthea ZIP").set_input_files(path)
        page.get_by_text("Inspect archive", exact=True).click()
    else:
        page.get_by_text("Open local " + fmt, exact=True).click()
    expect(page.get_by_text("Ingestion complete")).to_be_visible(timeout=120000)
    steps = page.locator(".safe .steps button")
    for i in range(6):
        if i in (1, 2, 3, 5):
            steps.nth(i).click()
        expect(steps.nth(i)).to_have_attribute("aria-current", "step", timeout=30000)
        check(
            page.locator("main").last.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),
            "Page overflow",
        )
        if i == 3:
            if fmt in ("STU3", "DSTU2"):
                page.get_by_label("Add stable record tokens").check()
            page.get_by_text("Preview transformations").click()
            page.get_by_text("Execute transformation").click()
    page.get_by_label("I reviewed the release").check()
    downloads = {}
    for kind, label in (
        ("csv", "Patient CSV"),
        ("fhir", "FHIR JSON"),
        ("pdf", "Privacy PDF"),
        ("metadata", "Metadata JSON"),
    ):
        if kind == "fhir" and fmt not in ("STU3", "DSTU2"):
            continue
        with page.expect_download() as result:
            page.get_by_text(label, exact=True).click()
        downloads[kind] = result.value.path().read_bytes()

    meta = json.loads(downloads.pop("metadata"))
    check(meta["dataset"] == fingerprint and meta["source"] == fmt, "Source mismatch")
    for kind, data in downloads.items():
        check(
            meta["outputs"][kind]["sha256"] == hashlib.sha256(data).hexdigest(),
            "Download checksum mismatch",
        )
    rows = sum(
        1 for _ in csv.DictReader(io.StringIO(downloads["csv"].decode("utf-8-sig")))
    )
    pages = len(PdfReader(io.BytesIO(downloads["pdf"])).pages)
    assessment = meta["assessment"]
    check(
        rows == assessment["remaining"] and rows > 0 and pages > 0, "Invalid CSV or PDF"
    )
    if "fhir" in downloads:
        entries = json.loads(downloads["fhir"])["entry"]
        patients = {
            e["fullUrl"] for e in entries if e["resource"]["resourceType"] == "Patient"
        }
        link = "subject" if fmt == "STU3" else "patient"
        refs = [
            e["resource"][link]["reference"]
            for e in entries
            if e["resource"]["resourceType"] == "Condition"
        ]
        check(
            len(patients) == rows and refs and set(refs) <= patients,
            "FHIR link mismatch",
        )
    check(
        hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint, "Source changed"
    )
    print(
        json.dumps(
            {
                "format": fmt,
                "members": meta["members"],
                "records": meta["records"],
                "patients": meta["patients"],
                "retained": rows,
                "beforeK": assessment["before"]["minimum"],
                "afterK": assessment["after"]["minimum"],
                "sensitive": assessment["after"]["attributes"],
                "pdfPages": pages,
                "outputs": sorted(downloads),
                "fhirEntries": len(entries) if "fhir" in downloads else 0,
            }
        ),
        flush=True,
    )
    steps.first.click()
    page.get_by_text("Clear session and select another archive").click()
    expect(page.get_by_text("Choose Synthea archive")).to_be_visible()


def check_browser(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1440, "height": 940})
        errors = []
        page.on(
            "console", lambda m: errors.append("console") if m.type == "error" else None
        )
        page.on("pageerror", lambda e: errors.append("page error"))
        page.on(
            "request",
            lambda r: (
                errors.append("external HTTP")
                if r.url.startswith("http") and not r.url.startswith(url + "/")
                else None
            ),
        )
        page.on(
            "websocket",
            lambda ws: (
                errors.append("external socket")
                if not ws.url.startswith(url.replace("http:", "ws:") + "/")
                else None
            ),
        )
        page.set_default_timeout(30000)
        page.goto(url)
        page.locator(".engine").first.click()
        page.get_by_text("PRAJÑA SAFE", exact=True).click()
        for fmt, width in (
            ("CSV", 1440),
            ("STU3", 820),
            ("DSTU2", 390),
            ("C-CDA", 1440),
        ):
            exercise(page, fmt, width)
        browser.close()
        check(not errors, "Browser check failed " + ", ".join(sorted(set(errors))))


def main():
    check(
        all((directory() / name).is_file() for name in ARCHIVES.values()),
        "All four original ZIPs are required. See MAC_SETUP_GUIDE.md.",
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as folder:
        env = dict(
            os.environ,
            PRAJNA_DB=str(Path(folder) / "demo.sqlite3"),
            PRAJNA_SAFE_DIR=str(directory().resolve()),
        )
        env.setdefault("PRAJNA_PYTHON", sys.executable)
        proc = subprocess.Popen(
            ["./start.command", f"--server.port={port}"], cwd=ROOT, env=env
        )
        try:
            for _ in range(200):
                check(proc.poll() is None, "Server failed to start")
                try:
                    with urlopen(url + "/_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Server startup timed out")
            check_browser(url)
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    print("Four SAFE browser workflows passed on this host.")


if __name__ == "__main__":
    main()
