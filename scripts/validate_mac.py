"""Prepare an isolated Mac installation and record native evidence for the supplied ZIPs."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = {
    "CSV": ("csv", "2d96d9ea4dc099f433e648d6403a8651b5c5362c8d706ac8aeffb98ed33b5426"),
    "STU3": (
        "fhir_stu3",
        "48f2783c51154088effe6166a1b0a1c82ffe44d77e7f7c1da409b2d0e2e7198d",
    ),
    "DSTU2": (
        "fhir_dstu2",
        "ee2b7a324f6bb8048fff4380f4e8323647ebde2527e6e01fede2bb27c8a1a751",
    ),
    "C-CDA": (
        "ccda",
        "5c6be04915ab82d8970525da23764f981a412984a8cef8ba85ebc6ba085d15dd",
    ),
}


def verified_directory():
    custom = os.getenv("PRAJNA_SAFE_DIR")
    folders = (
        [Path(custom).expanduser()]
        if custom
        else [ROOT / ".data/synthea", Path.home() / "Downloads"]
    )
    for folder in folders:
        if all(
            (folder / f"synthea_sample_data_{key}_latest.zip").is_file()
            for key, _ in ARCHIVES.values()
        ):
            for label, (key, expected) in ARCHIVES.items():
                with (folder / f"synthea_sample_data_{key}_latest.zip").open(
                    "rb"
                ) as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                        raise RuntimeError(
                            f"{label} ZIP differs from the supplied snapshot. Check PRAJNA_SAFE_DIR."
                        )
            return folder.resolve()
    raise RuntimeError(
        "Place all four original ZIPs in one folder and set PRAJNA_SAFE_DIR."
    )


def test_summary(path):
    # Read only the JUnit file created by this run, never an uploaded document.
    cases = list(ET.parse(path).iter("testcase"))
    failures = sum(case.find("failure") is not None for case in cases)
    errors = sum(case.find("error") is not None for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    passed = len(cases) - failures - errors - skipped
    browser = sum(
        case.get("classname", "").split(".")[-1] == "test_browser"
        and not any(
            case.find(tag) is not None for tag in ("failure", "error", "skipped")
        )
        for case in cases
    )
    return (
        f"{passed} passed, {failures} failed, {errors} errors, {skipped} skipped. "
        f"{browser} browser tests passed."
    ), bool(cases and browser and not (failures or errors or skipped))


def record_workflows(output, record):
    formats = set()
    for line in output.splitlines():
        if not line.startswith('{"format":'):
            continue
        item = json.loads(line)
        fmt = item["format"]
        if fmt not in ARCHIVES:
            continue
        formats.add(fmt)
        record(
            f"- {fmt} processed {item['records']:,} source records. "
            f"Retained {item['retained']} of {item['patients']} patient rows. "
            f"Minimum k changed from {item['beforeK']} to {item['afterK']}. "
            f"CSV, metadata and {item['pdfPages']}-page PDF checked. "
            f"FHIR entries {item['fhirEntries']}."
        )
    return formats == ARCHIVES.keys()


def run(report):
    def record(text):
        print(text, flush=True)
        with report.open("a", encoding="utf-8") as stream:
            print(text, file=stream)

    def run_step(name, command):
        print(name, flush=True)
        if subprocess.run(command, cwd=ROOT, check=False).returncode:
            raise RuntimeError(f"{name} failed. See Terminal for details.")
        record(f"- {name} passed.")

    if sys.platform != "darwin":
        raise SystemExit("Mac validation requires macOS.")
    record("# PRAJÑA SAFE native Mac validation\n")
    record(datetime.now(UTC).isoformat() + "\n")
    try:
        chip = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
        ram = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]))
        record(
            f"- macOS {platform.mac_ver()[0]}, {chip}, {ram / 2**30:.1f} GiB, "
            f"Python {platform.python_version()} ({platform.machine()})."
        )
        if sys.version_info[:2] != (3, 11) or platform.machine() != "arm64":
            raise RuntimeError(
                "Use native arm64 Python 3.11 on the M3. Check Rosetta settings."
            )
        if not os.access(ROOT / "start.command", os.X_OK):
            raise RuntimeError("Run chmod u+x start.command in the project directory.")
        run_step("Launcher syntax", ["/bin/sh", "-n", "start.command"])
        os.environ["PRAJNA_SAFE_DIR"] = str(verified_directory())
        record("- All four original SHA-256 digests matched before testing.")
        # Never repurpose a user's existing virtual environment.
        venv = ROOT / ".venv"
        if venv.exists() or venv.is_symlink():
            venv = report.parent / "venv"
        run_step(
            "Isolated Python environment", [sys.executable, "-m", "venv", str(venv)]
        )
        python = str(venv / "bin/python")
        record(
            f"- Interpreter for future launches in this copy is `{Path(python).relative_to(ROOT)}`."
        )
        os.environ.update(
            PRAJNA_PYTHON=python,
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            TOKENIZERS_PARALLELISM="false",
            PIP_REQUIRE_VIRTUALENV="true",
        )
        pip = [python, "-m", "pip", "install", "--only-binary=:all:"]
        run_step("Update isolated pip", [*pip, "--upgrade", "pip"])
        run_step("Full app and test installation", [*pip, "-r", "requirements-dev.txt"])
        run_step("Dependency consistency", [python, "-m", "pip", "check"])
        if not shutil.which("chromium"):
            run_step(
                "Playwright Chromium installation",
                [python, "-m", "playwright", "install", "chromium"],
            )
        weights = ROOT / ".data/models/xrv-all-v1.safetensors"
        if not weights.exists() and not weights.is_symlink():
            run_step(
                "Vision model installation", [python, "-m", "prajna.vision.install"]
            )
        run_step(
            "MiniLM and Vision checksums",
            [
                python,
                "-c",
                (
                    "from prajna.clinical import model as c; from prajna.vision import model as v; "
                    "import hashlib,sys; c._verify_files(c.model_path()); "
                    "sys.exit(hashlib.sha256(v.WEIGHTS.read_bytes()).hexdigest() != v.SHA256)"
                ),
            ],
        )
        record("\n## Local browser and export checks\n")
        demo = subprocess.run(
            [python, "-m", "scripts.verify_safe"],
            cwd=ROOT,
            text=True,
            check=False,
            stdout=subprocess.PIPE,
        )
        workflows = record_workflows(demo.stdout, record)
        if demo.returncode or not workflows:
            record("- Browser walkthrough incomplete. Check the terminal error.")
        record("\n## Full regression suite\n")
        if not shutil.which("tesseract"):
            record(
                "- Tesseract was unavailable. Install English Tesseract to run the scan test."
            )
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "tests.xml"
            result = subprocess.run(
                [
                    python,
                    "-m",
                    "pytest",
                    "-q",
                    "-ra",
                    "--tb=short",
                    f"--junitxml={xml}",
                ],
                cwd=ROOT,
                check=False,
            )
            summary, complete = test_summary(xml)
        record("- " + summary)
        verified_directory()
        record("- All four source ZIPs retained their original SHA-256 digests.")
        record(
            "- Results apply to synthetic patient projections. Stable tokens are pseudonyms and permit linkage."
        )
        if demo.returncode or not workflows or result.returncode or not complete:
            raise RuntimeError(
                "At least one workflow or test failed, was skipped or did not finish."
            )
        record("\n**All browser workflows and regression tests passed on this Mac.**")
    except (
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
        ET.ParseError,
        ValueError,
    ) as exc:
        detail = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        record(f"\n**Incomplete** — {detail}")
        raise SystemExit(1) from exc


def main():
    if sys.platform != "darwin":
        raise SystemExit("Mac validation requires native macOS. No Mac report created.")
    os.umask(0o077)
    base = ROOT / ".data"
    base.mkdir(exist_ok=True)
    report = (
        Path(tempfile.mkdtemp(prefix="validation-", dir=base))
        / "MAC_VALIDATION_REPORT.md"
    )
    try:
        run(report)
    finally:
        print(f"Report saved at {report}")


if __name__ == "__main__":
    main()
