"""End-to-end tests start an isolated Streamlit process and use synthetic input."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright

PRIVATE_MARKER = "QA_PRIVATE_452"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def server_logs():
    with tempfile.TemporaryFile() as logs:
        yield logs
        logs.seek(0)
        output = logs.read()
        assert PRIVATE_MARKER.encode() not in output
        assert b"Uncaught app execution" not in output


@pytest.fixture(scope="module")
def server(tmp_path_factory, server_logs):
    db = tmp_path_factory.mktemp("workspace") / "browser.sqlite3"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app.py",
            "--server.headless=true",
            f"--server.port={port}",
        ],
        stdout=server_logs,
        stderr=subprocess.STDOUT,
        cwd=ROOT,
        env=dict(os.environ, PRAJNA_DB=str(db)),
    )
    try:
        for _ in range(100):
            try:
                with urlopen(url + "/_stcore/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("Streamlit did not start")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=shutil.which("chromium"))
            yield browser, url
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture
def page(server):
    browser, url = server
    t = browser.new_page(viewport={"width": 1366, "height": 900})
    errors = []
    external = []

    def check_console(message):
        if PRIVATE_MARKER in message.text:
            errors.append("Leaked marker in browser console")
        if message.type == "error":
            errors.append("Browser console error")

    t.on("console", check_console)
    t.on(
        "websocket",
        lambda ws: (
            external.append("External WebSocket")
            if not ws.url.startswith(url.replace("http:", "ws:") + "/")
            else None
        ),
    )
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.on(
        "request",
        lambda req: (
            external.append(req.url)
            if req.url.startswith("http") and not req.url.startswith(url + "/")
            else None
        ),
    )
    t.set_default_timeout(6000)
    t.goto(url)
    expect(t.locator(".engine")).to_have_count(4)
    yield t
    t.close()
    assert not errors
    assert not external


def test_pages_and_status(page):
    for button in page.locator("nav button").all():
        name = button.inner_text()
        button.click()
        expect(page.locator("h1")).to_contain_text(
            name if name != "Overview" else "Medical intelligence"
        )
    page.get_by_label("Workspace menu").click()
    page.locator("dialog").get_by_text("Workspaces", exact=True).click()
    expect(page.locator("h1")).to_have_text("Workspaces")
    page.get_by_label("System status").click()
    page.get_by_text("Refresh", exact=True).click()
    expect(page.locator(".toast")).to_have_text("Workspace refreshed")


def test_projects_and_import(page):
    def click(name):
        page.get_by_text(name, exact=True).click()

    def choose(data):
        page.locator("input[type=file]").set_input_files(data)
        click("Import dataset")

    click("New project")
    page.get_by_label("Project name").fill("Synthetic project")
    click("Create project")
    expect(page.locator("h1")).to_have_text("Synthetic project")
    click("Import data")
    with page.expect_download() as download:
        click("Download sample CSV")
    assert (
        download.value.path().read_bytes()
        == (ROOT / "samples/synthetic.csv").read_bytes()
    )
    choose({"name": "bad.csv", "mimeType": "text/csv", "buffer": b"a,b\n1"})
    expect(page.get_by_role("alert")).to_contain_text("header width")
    choose(ROOT / "samples/synthetic.csv")
    expect(page.locator(".shell main")).to_contain_text("4 rows · 3 columns")
    click("Import data")
    choose(ROOT / "samples/synthetic.csv")
    expect(page.get_by_role("alert")).to_contain_text("already exists")
    page.reload()
    expect(page.locator(".pair")).to_contain_text("Dataset imported")
    expect(page.locator(".metric strong")).to_have_text(["0", "0", "0", "0", "—"])
    page.locator(".engine").first.click()
    expect(page.locator(".shell main")).to_contain_text("synthetic.csv")
    page.keyboard.press("Control+k")
    page.get_by_role("textbox", name="Search").fill("synthetic.csv")
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_have_text("Synthetic project")
    page.get_by_label("Delete synthetic.csv").click()
    click("Cancel")
    page.get_by_label("Delete synthetic.csv").click()
    click("Delete")
    expect(page.locator(".shell main")).to_contain_text("No datasets yet")
    click("Delete project")
    click("Delete")
    expect(page.locator(".shell main")).to_contain_text("No projects yet")


def test_compact_and_theme(page):
    page.get_by_label("Switch theme").click()
    page.reload()
    expect(page.locator(".shell.light")).to_be_visible()
    for width in (1440, 1180, 1024, 820, 768, 390):
        page.set_viewport_size({"width": width, "height": 940})
        assert page.locator(".shell main").evaluate(
            "el => el.scrollWidth <= el.clientWidth"
        )
        for element in page.locator(".engine").all():
            box = element.bounding_box()
            assert box["x"] >= 0 and box["width"] + box["x"] <= width
    page.get_by_label("Menu", exact=True).click()
    page.locator("nav").get_by_text("Data Import").click()
    expect(page.locator(".drop")).to_be_visible()


def test_drag_drop_new_project(page):
    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Drop demo")
    drop = page.locator(".drop")
    drop.evaluate("""el => {
        const data = new DataTransfer();
        data.items.add(new File(['[{"code":"DEMO"}]'], "demo.json", {type:"application/json"}));
        el.dispatchEvent(new DragEvent("drop", {dataTransfer:data, bubbles:true}));
    }""")
    page.get_by_text("Import dataset", exact=True).click()
    expect(page.locator("h1")).to_have_text("Drop demo")
    expect(page.locator(".shell main")).to_contain_text("demo.json")
    page.get_by_text("Delete project", exact=True).click()
    page.get_by_text("Delete", exact=True).click()
    expect(page.locator("h1")).to_have_text("Workspaces")


def test_privacy_end_to_end(page):
    import csv
    import json

    from pypdf import PdfReader

    def click(text):
        page.get_by_text(text, exact=True).click()

    click("Import data")
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Privacy demo")
    page.locator("input[type=file]").set_input_files(ROOT / "samples/privacy-demo.csv")
    click("Import dataset")
    click("Open privacy")
    click("Reveal first rows")
    expect(page.locator(".privacy")).to_contain_text("Demo A")
    click("Review columns")
    expect(page.get_by_label("Classification for email")).to_have_value("Direct")
    page.get_by_label("Target k").fill("1")
    click("Run assessment")
    expect(page.get_by_role("alert")).to_contain_text("whole target")
    page.get_by_label("Target k").fill("3")
    page.get_by_label("Remove groups smaller than k").check()
    click("Run assessment")
    expect(page.locator(".pstats b")).to_have_text(["4", "100.0%", "8", "2", "0"])
    expect(page.locator(".privacy")).to_contain_text("0.25")
    page.locator(".riskrows summary").click()
    expect(page.locator(".riskrows tbody tr")).to_have_count(10)
    click("Export results")
    expect(page.get_by_text("Download CSV")).to_be_disabled()
    page.locator(".ack input").check()
    files = {}
    for fmt in ["CSV", "JSON", "PDF"]:
        with page.expect_download() as download:
            click("Download " + fmt)
        files[fmt] = download.value.path()
    with files["CSV"].open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 8 and rows[0]["zip_code"] == "043"
    assert "email" not in rows[0] and "patient_name" not in rows[0]
    assert json.loads(files["JSON"].read_bytes()) == rows
    assert "Privacy assessment" in PdfReader(files["PDF"]).pages[0].extract_text()
    page.reload()
    expect(page.locator(".metric strong")).to_have_text(["1", "10", "30", "0", "—"])
    expect(page.locator(".pair")).to_contain_text("Privacy assessment")
    click("Reports")
    page.locator(".panel .row").click()
    expect(page.locator(".pstats b")).to_have_text(["4", "100.0%", "8", "2", "0"])
    page.locator(".steps button").nth(1).click()
    page.get_by_label("Classification for bmi").select_option("Direct")
    expect(page.locator(".steps button").last).to_be_disabled()
    click("Run assessment")
    expect(page.locator(".compare").first).to_be_visible()
    click("Overview")
    expect(page.locator(".metric strong")).to_have_text(["1", "10", "39", "0", "—"])
    page.locator(".pair .panel").first.locator(".row").first.click()
    click("Delete project")
    click("Delete")
    expect(page.locator("h1")).to_have_text("Workspaces")
    click("Overview")
    expect(page.locator(".metric strong")).to_have_text(["0", "0", "0", "0", "—"])


def test_json_review_and_multiframe_download(page):
    import json

    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("JSON project")
    rows = [{"city": "Demo", "custom": "a" * 68000}] * 48
    page.locator("input[type=file]").set_input_files(
        {
            "name": "demo.json",
            "mimeType": "application/json",
            "buffer": json.dumps(rows).encode(),
        }
    )
    page.get_by_text("Import dataset", exact=True).click()
    page.get_by_text("Open privacy", exact=True).click()
    page.set_viewport_size({"width": 820, "height": 1180})
    page.get_by_text("Review columns", exact=True).click()
    expect(page.get_by_text("Run assessment")).to_be_disabled()
    page.get_by_label("Classification for custom").select_option("Sensitive")
    page.get_by_text("Run assessment").click()
    expect(page.locator(".notice")).to_contain_text("Duplicate rows")
    page.get_by_text("Export results").click()
    page.locator(".ack input").check()
    with page.expect_download(timeout=15000) as download:
        page.get_by_text("Download JSON").click()
    assert json.loads(download.value.path().read_bytes()) == rows


def test_review_error_redaction_and_pseudonymised_json_exports(page):
    import json

    from pypdf import PdfReader

    def click(text):
        page.get_by_text(text, exact=True).click()

    def upload(raw):
        page.locator("input[type=file]").set_input_files(
            {"name": "review.json", "mimeType": "application/json", "buffer": raw}
        )
        click("Import dataset")

    click("Import data")
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Review QA")
    upload(b'{"patient_name":"' + PRIVATE_MARKER.encode() + b'"')
    expect(page.get_by_role("alert")).to_contain_text("could not be validated")
    expect(page.get_by_role("alert")).not_to_contain_text(PRIVATE_MARKER)
    upload(
        json.dumps(
            [
                {
                    "patient_name": PRIVATE_MARKER,
                    "dob": PRIVATE_MARKER,
                    "city": "demo",
                    "dx": dx,
                }
                for dx in [None, "X", "Y"]
            ]
        ).encode()
    )
    click("Open privacy")
    click("Review columns")
    click("Run assessment")
    expect(page.get_by_role("alert")).to_contain_text("YYYY-MM-DD")
    expect(page.get_by_role("alert")).not_to_contain_text(PRIVATE_MARKER)
    page.get_by_label("Method for dob").select_option("Remove")
    role = page.get_by_label("Classification for patient_name")
    method = page.get_by_label("Method for patient_name")
    role.select_option("Sensitive")
    expect(method).to_have_value("Remove")
    method.select_option("Keep")
    expect(page.get_by_text("Run assessment")).to_be_disabled()
    page.get_by_label("Confirm false positive for patient_name").check()
    expect(page.get_by_text("Run assessment")).to_be_enabled()
    role.select_option("Direct")
    expect(method).to_have_value("Remove")
    page.get_by_label("Add stable record tokens").check()
    expect(page.locator(".privacy")).not_to_contain_text("Anonymisation")
    click("Run assessment")
    expect(page.locator(".notice")).to_contain_text("Pseudonymised output")
    expect(page.locator(".privacy")).not_to_contain_text(PRIVATE_MARKER)
    click("Export results")
    expect(page.locator(".privacy")).to_contain_text("Pseudonymised dataset")
    page.locator(".ack input").check()
    for fmt in ("JSON", "CSV", "PDF"):
        with page.expect_download() as download:
            click("Download " + fmt)
        path = download.value.path()
        if fmt == "PDF":
            text = " ".join(p.extract_text() for p in PdfReader(path).pages)
            assert "Pseudonymised" in text and "anonymised" not in text.lower()
        else:
            text = path.read_text(encoding="utf-8-sig")
            assert (
                "record_token" in text
                and "patient_name" not in text
                and "dob" not in text
            )
            if fmt == "JSON":
                records = json.loads(text)
                assert len({r["record_token"] for r in records}) == 3
                assert records[0]["dx"] is None
        assert PRIVATE_MARKER not in text


def test_almost_complete_k_coverage_is_not_displayed_as_complete(page):
    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Coverage boundaries")
    page.locator("input[type=file]").set_input_files(
        {
            "name": "groups.csv",
            "mimeType": "text/csv",
            "buffer": b"city\n" + b"north\n" * 49999 + b"south\n",
        }
    )
    page.get_by_text("Import dataset", exact=True).click()
    page.get_by_text("Open privacy", exact=True).click()
    page.get_by_text("Review columns", exact=True).click()
    page.get_by_text("Run assessment", exact=True).click()
    expect(page.locator(".pstats b").nth(1)).to_have_text(">99.9%")
    page.locator(".riskrows summary").last.click()
    expect(page.locator(".riskrows").last.locator("td")).to_have_text(["50000", "1"])


def test_search_shortcut_while_profiling(page):
    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Keyboard navigation")
    page.locator("input[type=file]").set_input_files(ROOT / "samples/synthetic.csv")
    page.get_by_text("Import dataset", exact=True).click()
    expect(page.get_by_text("Open privacy", exact=True)).to_be_visible()
    # Send the shortcut at the loading transition, even on a fast localhost run.
    page.locator(".shell").evaluate("""shell => {
        const observer = new MutationObserver(() => {
            if (shell.querySelector('.loading')?.textContent.includes('Profiling')) {
                observer.disconnect();
                window.dispatchEvent(new KeyboardEvent('keydown', {key:'k',ctrlKey:true}));
            }
        });
        observer.observe(shell,{childList:true,subtree:true});
    }""")
    page.get_by_text("Open privacy", exact=True).click()
    expect(page.get_by_role("textbox", name="Search")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text("Review columns", exact=True)).to_be_visible()


def test_clinical_review_in_browser(page):
    import json

    page.locator(".engine").nth(1).click()
    page.get_by_label("Clinical note", exact=True).fill(
        f"{PRIVATE_MARKER}. No fever. Possible asthma. Biopsy of the liver."
    )
    page.get_by_text("Extract entities", exact=True).click()
    expect(page.get_by_label("Assertion 1", exact=True)).to_have_value("Negative")
    expect(page.get_by_label("Assertion 2", exact=True)).to_have_value("Uncertain")
    page.get_by_label("Assertion 2", exact=True).select_option("Historical")
    page.get_by_text("Apply review", exact=True).click()
    expect(page.locator(".findings")).to_contain_text("Reviewed in this session")
    with page.expect_download() as file:
        page.get_by_text("Clinical JSON", exact=True).click()
    result = json.loads(file.value.path().read_bytes())
    assert result["reviewed"]
    source = page.get_by_label("Clinical note", exact=True).input_value()
    for row in result["entities"]:
        assert row["value"] == source[row["start"] : row["end"]]
        assert row["evidence"] in source
    assert result["entities"][1]["assertion"] == "Historical"
    assert result["links"][0]["evidence"] == "Biopsy of the liver"


def test_library_in_browser(page):
    import pymupdf

    doc = pymupdf.open()
    doc.set_metadata({"title": "Demonstration guide"})
    doc.new_page().insert_text((65, 75), PRIVATE_MARKER)
    doc.new_page().insert_text(
        (65, 75), "Hypertension treatment includes lifestyle changes and exercise."
    )
    doc.set_toc([[1, "Cardiology", 2], [2, "Management", 2]])
    page.locator(".engine").nth(1).click()
    page.get_by_text("PRAJÑA Knowledge", exact=True).click()
    picker = page.locator(".indexer input[type=file]")
    picker.set_input_files(
        {"name": "guide.pdf", "mimeType": "application/pdf", "buffer": doc.tobytes()}
    )
    page.get_by_label("I have permission", exact=False).check()
    page.get_by_text("Index document", exact=True).click()
    expect(page.get_by_text("Demonstration guide", exact=True)).to_be_visible(
        timeout=60000
    )
    page.reload()
    page.locator(".engine").nth(1).click()
    page.get_by_text("PRAJÑA Knowledge", exact=True).click()
    question = page.get_by_label("Medical question", exact=True)
    question.fill("How is high blood pressure managed?")
    question.press("Enter")
    expect(page.locator(".best blockquote")).to_have_text(
        "Hypertension treatment includes lifestyle changes and exercise.", timeout=15000
    )
    expect(page.locator(".best")).to_contain_text("PDF page 2")
    expect(page.locator(".best")).to_contain_text("Cardiology · Management")
    question.fill("What causes bone fractures?")
    question.press("Enter")
    expect(page.locator(".evidence")).to_contain_text(
        "do not contain sufficient evidence"
    )
    expect(page.locator(".best")).to_have_count(0)
    page.get_by_label("Delete Demonstration guide").click()
    page.get_by_text("Remove reference", exact=True).click()
    expect(page.get_by_text("Your library is empty")).to_be_visible()


def test_project_clinical_review_survives_navigation(page):
    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Synthetic notes")
    page.locator("input[type=file]").set_input_files(
        {
            "name": "case.txt",
            "mimeType": "text/plain",
            "buffer": b"Reports malaise. No cough.",
        }
    )
    page.get_by_text("Import dataset", exact=True).click()
    page.get_by_text("Open clinical", exact=True).click()
    note = page.get_by_label("Clinical note", exact=True)
    expect(note).to_have_value("Reports malaise. No cough.")
    note.evaluate("e => e.setSelectionRange(8, 15)")
    page.get_by_text("Add selected phrase", exact=True).click()
    page.get_by_label("Assertion 1", exact=True).select_option("Positive")
    page.get_by_text("Save review", exact=True).click()
    expect(page.locator(".findings")).to_contain_text("Review saved")
    page.reload()
    page.locator(".engine").nth(1).click()
    page.get_by_label("Clinical note source").select_option(
        label="Synthetic notes / case.txt"
    )
    expect(page.locator(".findings")).to_contain_text("Review saved")
    expect(page.locator(".clinical tbody strong")).to_have_text(["malaise", "cough"])
    expect(page.get_by_label("Assertion 1", exact=True)).to_have_value("Positive")
    expect(page.get_by_label("Assertion 2", exact=True)).to_have_value("Negative")


@pytest.mark.parametrize("width,height", [(1440, 1000), (820, 1180), (390, 844)])
def test_clinical_and_knowledge_layout(page, width, height):
    def check_layout():
        for selector in (".shell main", ".clinical"):
            assert page.locator(selector).evaluate(
                "e => e.scrollWidth <= e.clientWidth + 1"
            ), selector

    page.set_viewport_size({"width": width, "height": height})
    page.locator(".engine").nth(1).click()
    page.locator('.clinical input[accept=".txt"]').set_input_files(
        ROOT / "samples/clinical-demo.txt"
    )
    page.get_by_text("Extract entities", exact=True).click()
    expect(page.locator(".findings")).to_contain_text("hypertension")
    check_layout()
    page.get_by_label("Assertion 1", exact=True).select_option("Uncertain")
    page.get_by_text("Apply review", exact=True).click()
    expect(page.locator(".findings")).to_contain_text("Reviewed in this session")
    page.get_by_text("PRAJÑA Knowledge", exact=True).click()
    picker = page.locator(".indexer input[type=file]")
    picker.set_input_files(
        {
            "name": "invalid.pdf",
            "mimeType": "application/pdf",
            "buffer": b"%PDF-1.7 " + PRIVATE_MARKER.encode(),
        }
    )
    permission = page.get_by_label("I have permission")
    permission.check()
    page.get_by_text("Index document", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("could not be read")
    expect(page.get_by_role("alert")).not_to_contain_text(PRIVATE_MARKER)
    picker.set_input_files(ROOT / "samples/reference-demo.pdf")
    expect(permission).not_to_be_checked()
    permission.check()
    page.get_by_text("Index document", exact=True).click()
    expect(page.get_by_text("Synthetic clinical handbook", exact=True)).to_be_visible(
        timeout=60000
    )
    check_layout()
    page.get_by_label("Medical question").fill("How is high blood pressure managed?")
    page.locator(".ask button").click()
    expect(page.locator(".best")).to_contain_text("PDF page 3", timeout=15000)
    page.locator(".best summary").click()
    quote = page.locator(".best blockquote").first.inner_text()
    assert quote in page.locator(".best details blockquote").inner_text()
    check_layout()
    page.get_by_label("Delete Synthetic clinical handbook").click()
    page.get_by_text("Remove reference", exact=True).click()
    expect(page.get_by_text("Your library is empty")).to_be_visible()


def test_cancel_index_in_browser(page):
    page.locator(".engine").nth(1).click()
    page.get_by_text("PRAJÑA Knowledge", exact=True).click()
    page.locator(".indexer input[type=file]").set_input_files(
        ROOT / "samples/reference-demo.pdf"
    )
    page.get_by_label("I have permission").check()
    # Cancel even if the tiny demo's last batch completes in a single frame.
    page.locator(".shell").evaluate("""shell => {
        const observer = new MutationObserver(() => {
            const button = shell.querySelector('.loading button')
            if (button && shell.querySelector('.loading progress')) {
                observer.disconnect()
                button.click()
            }
        })
        observer.observe(shell, {childList: true, subtree: true})
    }""")
    page.get_by_text("Index document", exact=True).click()
    expect(page.locator(".toast")).to_have_text("Indexing cancelled", timeout=60000)
    page.reload()
    page.locator(".engine").nth(1).click()
    page.get_by_text("PRAJÑA Knowledge", exact=True).click()
    expect(page.get_by_text("Your library is empty")).to_be_visible()


def test_vision_image_to_citations_and_exports(page):
    import json

    from PIL import Image

    page.locator(".engine").nth(2).click()
    page.get_by_label("Medical image").set_input_files(
        ROOT / "samples/chest-phantom.png"
    )
    page.get_by_label("Modality", exact=True).select_option("Chest X-ray")
    page.get_by_label("I have permission to use").check()
    page.get_by_text("Prepare image", exact=True).click()
    expect(page.get_by_alt_text("Original preview")).to_be_visible()
    expect(page.locator(".v-viewer h3")).to_contain_text("Synthetic phantom")
    expect(page.locator(".vision")).to_contain_text("no clinical meaning")
    page.get_by_text("Contrast", exact=True).click()
    expect(page.get_by_alt_text("Enhanced grayscale")).to_be_visible()
    page.get_by_text("Run chest analysis", exact=True).click()
    expect(page.locator(".v-scores button")).to_have_count(18, timeout=60000)
    expect(page.locator(".vision")).to_contain_text("Uncalibrated research scores")
    page.locator(".v-scores button").filter(has_text="Effusion").click()
    expect(page.get_by_label("Medical question")).to_have_value("What is effusion?")
    expect(page.get_by_alt_text("Overlay", exact=True)).to_be_visible()
    expect(page.locator(".vision")).to_contain_text("No indexed evidence")
    page.locator(".indexer input[type=file]").set_input_files(
        ROOT / "samples/radiology-demo.pdf"
    )
    page.get_by_label("I have permission to store").check()
    page.get_by_text("Index document", exact=True).click()
    expect(page.get_by_text("Radiology teaching cards", exact=True)).to_be_visible(
        timeout=60000
    )
    page.locator(".ask button").click()
    expect(page.locator(".evidence")).to_contain_text("PDF page 2", timeout=15000)
    expect(page.locator(".evidence")).to_contain_text("Chest radiography · Pleura")
    expect(page.locator(".vision")).to_contain_text(
        "cannot confirm a finding in this image"
    )
    expect(page.locator(".evidence")).not_to_contain_text("Answer excerpt")
    expect(page.locator(".evidence blockquote").first).to_have_text(
        "Pleural effusion is fluid in the pleural space."
    )
    for width in [1440, 820, 390]:
        page.set_viewport_size({"width": width, "height": 960})
        assert page.locator(".shell main").evaluate(
            "e=>e.scrollWidth<=e.clientWidth+1"
        ), width
        expect(page.locator(".v-maps img").last).to_be_visible()
    with page.expect_download() as download:
        page.get_by_text("Vision JSON", exact=True).click()
    report = json.loads(download.value.path().read_text())
    assert report["source"]["modality"] == "Synthetic phantom"
    assert report["source"]["syntheticPhantom"] is True
    assert "no clinical meaning" in report["notice"]
    assert "uncalibrated" in report["analysis"]["model"]["scores"]
    assert "do not confirm" in report["backgroundOnly"]
    assert report["references"]["answer"] is None
    assert report["analysis"]["selected"] == "Effusion"
    assert report["references"]["hits"][0]["page"] == 2
    assert "data:image" not in json.dumps(report)
    with page.expect_download() as overlay:
        page.get_by_text("Overlay PNG", exact=True).click()
    assert overlay.value.suggested_filename == "synthetic-phantom-activation.png"
    with Image.open(overlay.value.path()) as im:
        assert im.size == (224, 248) and not im.info
        assert len(im.crop((0, 224, 224, 248)).getcolors()) > 1
    page.get_by_label("Medical question").fill("What is a wrist fracture?")
    page.locator(".ask button").click()
    expect(page.locator(".evidence")).to_contain_text(
        "do not contain sufficient evidence"
    )
    page.get_by_label("Delete Radiology teaching cards").click()
    page.get_by_text("Remove reference", exact=True).click()
    expect(page.get_by_text("Your library is empty")).to_be_visible()
    for mode in ("MRI", "CT", "Ultrasound", "Histopathology"):
        page.get_by_label("Modality", exact=True).select_option(mode)
        expect(page.locator(".v-scores")).to_have_count(0)
        page.get_by_label("I have permission to use").check()
        page.get_by_text("Prepare image", exact=True).click()
        expect(page.get_by_text("Viewer only.", exact=False)).to_be_visible()
        expect(page.get_by_text("Run chest analysis", exact=True)).to_be_disabled()


def test_vision_invalid_file_redacted(page):
    page.locator(".engine").nth(2).click()
    page.get_by_label("Medical image").set_input_files(
        {"name": "bad.png", "mimeType": "image/png", "buffer": PRIVATE_MARKER.encode()}
    )
    page.get_by_label("Modality", exact=True).select_option("Chest X-ray")
    page.get_by_label("I have permission to use").check()
    page.get_by_text("Prepare image", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Invalid or unsupported image")
    expect(page.get_by_role("alert")).not_to_contain_text(PRIVATE_MARKER)


def open_refinery(page, project, name, content):
    page.get_by_text("New project", exact=True).click()
    page.get_by_label("Project name").fill(project)
    page.get_by_text("Create project", exact=True).click()
    page.get_by_text("Import data", exact=True).first.click()
    page.locator("input[type=file]").set_input_files(
        {"name": name, "mimeType": "text/plain", "buffer": content}
    )
    page.get_by_text("Import dataset", exact=True).click()
    page.get_by_text("Open refinery", exact=True).click()
    expect(page.locator(".refinery .pstats")).to_be_visible()


def test_refinery_pipeline_and_reports(page):
    import json

    open_refinery(
        page,
        "Refinery demo",
        "research.csv",
        (ROOT / "samples/refinery-demo.csv").read_bytes(),
    )

    def click(label):
        page.locator(".refinery").get_by_text(label, exact=True).first.click()

    for width in (1440, 820, 390):
        page.set_viewport_size({"width": width, "height": 960})
        expect(page.locator(".r-grid")).to_be_visible()
        assert page.locator(".shell main").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    click("Clean")
    click("Preview change")
    expect(page.locator(".r-preview")).to_contain_text("11 rows after")
    click("Cancel preview")
    expect(page.locator(".pstats")).to_contain_text("12")
    click("Preview change")
    click("Confirm and apply")
    expect(page.locator(".pstats")).to_contain_text("11")
    click("Harmonise")
    page.get_by_label("Source column").select_option("site")
    page.get_by_label("Mapping dictionary").fill("SOUTH => South")
    page.get_by_label("Mapping source").fill("Demo codebook")
    page.get_by_label("Dictionary version").fill("v1")
    click("Preview change")
    expect(page.locator(".r-preview")).to_contain_text("Unmapped")
    click("Confirm and apply")
    expect(page.locator(".r-preview")).to_have_count(0)
    click("Outliers")
    page.get_by_label("Source column").select_option("weight_kg")
    click("Check outliers")
    expect(page.locator(".r-bars progress")).to_have_count(12)
    click("Features")
    page.get_by_label("Source column").select_option("weight_kg")
    page.get_by_label("Denominator").select_option("height_cm")
    page.get_by_label("Feature name").fill("mass_ratio")
    click("Preview change")
    click("Confirm and apply")
    expect(page.locator(".r-preview")).to_have_count(0)
    click("ML preparation")
    page.get_by_label("Target variable").select_option("outcome")
    page.get_by_label("Subject field").select_option("subject_id")
    page.get_by_label("Feature · weight_kg").select_option("numeric")
    page.get_by_label("Feature · site").select_option("categorical")
    click("Preview split")
    expect(page.locator(".r-preview")).to_contain_text(
        "Overlapping identifier fields · None detected"
    )
    assert page.locator(".shell main").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    click("Confirm and apply")
    expect(page.locator(".r-preview")).to_have_count(0)
    click("Export")
    expect(page.get_by_text("Cleaned JSON", exact=True)).to_be_disabled()
    page.get_by_label("mass_ratio", exact=True).check()
    page.get_by_label("I reviewed the fields").check()
    with page.expect_download() as saved:
        click("Cleaned JSON")
    rows = json.loads(saved.value.path().read_text())
    assert len(rows) == 11 and list(rows[0]) == ["mass_ratio"]
    with page.expect_download() as saved:
        click("Training CSV")
    assert saved.value.suggested_filename == "prajna-refinery-train.csv"
    assert "subject_id" not in saved.value.path().read_text()
    page.set_viewport_size({"width": 1440, "height": 960})
    page.get_by_text("Reports", exact=True).first.click()
    page.get_by_text("Revision 4", exact=True).click()
    expect(page.locator(".refinery")).to_contain_text("Research readiness · outcome")
    click("History")
    expect(page.locator(".refinery")).to_contain_text("4 active steps")
    click("Preview undo")
    click("Confirm and apply")
    expect(page.locator(".refinery")).to_contain_text("3 active steps")


def test_refinery_json_error_and_confirmation(page):
    import json

    raw = json.dumps([{"age": PRIVATE_MARKER}, {"age": "35"}]).encode()
    open_refinery(page, "Research errors", "demo.json", raw)
    page.locator(".r-tabs").get_by_text("Clean", exact=True).click()
    page.get_by_label("Operation", exact=True).select_option("Convert")
    page.get_by_text("Preview change", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Expected finite numbers")
    expect(page.get_by_role("alert")).not_to_contain_text(PRIVATE_MARKER)
    page.get_by_label("Operation", exact=True).select_option("Exclude invalid numbers")
    page.get_by_text("Preview change", exact=True).click()
    expect(page.locator(".r-preview")).to_contain_text("Row excluded")
    page.get_by_text("Confirm and apply", exact=True).click()
    expect(page.locator(".refinery")).to_contain_text("Revision 1")


def test_refinery_clinical_handoff(page):
    page.get_by_text("Import data", exact=True).click()
    page.locator("select").select_option(value="")
    page.get_by_label("Project name").fill("Research handoff")
    page.locator("input[type=file]").set_input_files(
        {
            "name": "cohort.txt",
            "mimeType": "text/plain",
            "buffer": b"No cough. Synthetic detail.",
        }
    )
    page.get_by_text("Import dataset", exact=True).click()
    page.get_by_text("Open clinical", exact=True).click()
    page.get_by_label("Assertion 1", exact=True).select_option("Positive")
    page.get_by_text("Save review", exact=True).click()
    expect(page.locator(".findings")).to_contain_text("Review saved")
    page.get_by_text("Data Refinery", exact=True).first.click()
    page.locator(".r-transfer summary").click()
    option = (
        page.get_by_label("Reviewed source")
        .locator("option")
        .filter(has_text="Research handoff")
    )
    page.get_by_label("Reviewed source").select_option(
        value=option.get_attribute("value")
    )
    create = page.get_by_text("Create research snapshot", exact=True)
    expect(create).to_be_disabled()
    page.get_by_label("I reviewed this source").check()
    create.click()
    expect(page.locator(".refinery")).to_contain_text("Reviewed Clinical mentions")
    expect(page.locator(".r-grid")).to_contain_text("cough")
    expect(page.locator(".r-grid")).not_to_contain_text("Synthetic detail")


def test_safe_upload_review_and_exports(page):
    import io
    import json
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "patients.csv",
            "Id,FIRST,GENDER,ZIP,BIRTHDATE\n"
            + "".join(f"{i},{PRIVATE_MARKER},F,02120,1980-01-01\n" for i in range(4)),
        )
    page.locator(".engine").first.click()
    page.get_by_text("PRAJÑA SAFE", exact=True).click()
    page.get_by_label("Synthea ZIP").set_input_files(
        {"name": "sample.zip", "mimeType": "application/zip", "buffer": buf.getvalue()}
    )
    page.get_by_text("Inspect archive", exact=True).click()
    expect(page.get_by_text("Ingestion complete")).to_be_visible()
    steps = page.locator(".safe .steps button")
    for i in (1, 2, 3):
        steps.nth(i).click()
        expect(steps.nth(i)).to_have_attribute("aria-current", "step")
    expect(page.get_by_label("Method for patient_id")).to_have_count(0)
    page.get_by_label("Target k", exact=True).fill("2")
    page.get_by_text("Preview transformations").click()
    page.get_by_text("Execute transformation").click()
    expect(steps.nth(4)).to_have_attribute("aria-current", "step")
    steps.nth(5).click()
    expect(page.get_by_text("Patient CSV")).to_be_disabled()
    page.get_by_label("I reviewed the release").check()
    for title in ("Patient CSV", "Privacy PDF", "Metadata JSON"):
        with page.expect_download() as result:
            page.get_by_text(title, exact=True).click()
        data = result.value.path().read_bytes()
        assert PRIVATE_MARKER.encode() not in data
        if title == "Patient CSV":
            assert data.count(b"\n") == 5 and b"patient_id" not in data
        elif title == "Privacy PDF":
            assert data.startswith(b"%PDF")
        else:
            meta = json.loads(data)
            assert meta["assessment"]["plan"]["k"] == 2
            assert set(meta["outputs"]) == {"csv", "pdf"}
    steps.first.click()
    page.get_by_text("Clear session and select another archive").click()
    expect(page.get_by_text("Choose Synthea archive")).to_be_visible()


def test_safe_large_fhir_upload(page):
    """Exercise the actual client frame limit with the largest Theme 1 ZIP."""
    import json

    from prajna.privacy.safe.service import ARCHIVES, directory

    path = directory() / ARCHIVES["STU3"]
    if not path.is_file():
        pytest.skip("Place the supplied STU3 archive in PRAJNA_SAFE_DIR")
    page.set_viewport_size({"width": 820, "height": 1050})
    page.locator(".engine").first.click()
    page.get_by_text("PRAJÑA SAFE", exact=True).click()
    page.get_by_label("Source format").select_option("STU3")
    page.get_by_label("Synthea ZIP").set_input_files(path)
    page.get_by_text("Inspect archive", exact=True).click()
    expect(page.get_by_text("Ingestion complete")).to_be_visible(timeout=90000)
    steps = page.locator(".safe .steps button")
    steps.nth(3).click()
    page.get_by_label("Add stable record tokens").check()
    page.get_by_text("Preview transformations").click()
    page.get_by_text("Execute transformation").click()
    steps.nth(5).click()
    page.get_by_label("I reviewed the release").check()
    with page.expect_download() as download:
        page.get_by_text("FHIR JSON", exact=True).click()
    entries = json.loads(download.value.path().read_bytes())["entry"]
    patients = {
        e["fullUrl"] for e in entries if e["resource"]["resourceType"] == "Patient"
    }
    conditions = [
        e["resource"] for e in entries if e["resource"]["resourceType"] == "Condition"
    ]
    assert patients and conditions
    assert all(c["subject"]["reference"] in patients for c in conditions)


def test_understand_case_to_figure(page):
    import json

    page.locator(".engine").nth(1).click()
    page.get_by_text("PRAJÑA Understand", exact=True).click()
    tab = page.locator(".understand")

    def click(name):
        tab.get_by_text(name, exact=True).click()

    click("Open synthetic demo")
    expect(tab.get_by_label("Indexed case")).to_be_visible(timeout=60000)
    tab.get_by_label("Indexed case").select_option("airway")
    expect(tab.get_by_label("Assertion 3", exact=True)).to_have_value("Negative")
    expect(tab.get_by_label("Assertion 6", exact=True)).to_have_value("Hypothetical")
    tab.get_by_label("Assertion 1", exact=True).select_option("Uncertain")
    expect(tab.get_by_text("FORM", exact=True)).to_be_disabled()
    click("Save review")
    expect(tab).to_contain_text("Review saved")
    click("FORM")
    with page.expect_download() as event:
        click("FHIR-shaped JSON")
    obj = json.loads(event.value.path().read_bytes())
    assert obj["item"][2]["answer"][0]["evidence"] == "Diagnosis: asthma."
    assert obj["collection"] == "demo"
    click("SEARCH")
    tab.get_by_label("Phenotype query").fill("wheezing and difficulty breathing")
    click("Find passages")
    expect(tab.locator("article").first).to_contain_text("airway")
    tab.get_by_text("Read case", exact=True).first.click()
    expect(tab.get_by_label("Assertion 1", exact=True)).to_have_value("Uncertain")
    click("LINK")
    click("View figure #1")
    expect(tab.locator("img")).to_be_visible()
    expect(tab).to_contain_text("Geometric marker")
    for width in (1366, 820, 390):
        page.set_viewport_size({"width": width, "height": 850})
        for selector in (".shell main", ".clinical", ".understand"):
            assert page.locator(selector).evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    click("Read linked case · airway")
    expect(tab.get_by_label("Case narrative")).to_have_value(
        obj["item"][0]["answer"][0]["evidence"]
        + " No fever. Diagnosis: asthma. She was treated with salbutamol. She improved. If cough develops, reassess. Figure 1 shows the example marker."
    )
    click("DESCRIBE")
    tab.locator('input[accept=".webp"]').set_input_files(
        {
            "name": "bad.webp",
            "mimeType": "image/webp",
            "buffer": PRIVATE_MARKER.encode(),
        }
    )
    expect(page.locator(".clinical [role=alert]")).to_contain_text("WebP")
