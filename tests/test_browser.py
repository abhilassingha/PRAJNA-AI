"""End-to-end tests start an isolated Streamlit process and use synthetic input."""

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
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
