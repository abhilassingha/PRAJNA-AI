"""Page-bounded PDF text extraction, optional local English OCR and chunking."""

import re
import shutil
import subprocess
import threading
from dataclasses import dataclass
from functools import lru_cache

from prajna.validation import Invalid

from .model import offsets

MAX_PDF = 30 * 1024**2
MAX_PAGES = 1000
MAX_CHARS = 3_000_000
MAX_CHUNKS = 8000
_pdf_lock = threading.Lock()


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    chapter: str
    section: str
    ocr: bool
    partial_start: bool = False


@lru_cache(maxsize=1)
def ocr_available():
    if not shutil.which("tesseract"):
        return False
    try:
        langs = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, timeout=4, check=True
        )
        return b"eng" in langs.stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return False


def _ocr(page):
    import pymupdf

    scale = min(3, 2400 / max(page.rect.width, page.rect.height, 1))
    pix = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False
    )
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng"],
            input=pix.tobytes("png"),
            capture_output=True,
            timeout=25,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        raise Invalid(
            "OCR failed or timed out. Check Tesseract English data or use a searchable PDF."
        ) from None
    return result.stdout.decode("utf-8").strip()


def extract_pdf(raw, use_ocr=False):
    if not raw.startswith(b"%PDF-") or len(raw) > MAX_PDF:
        raise Invalid("Choose a valid PDF of up to 30 MiB.")
    if use_ocr and not ocr_available():
        raise Invalid(
            "English OCR is unavailable. Install Tesseract with English data."
        )
    with _pdf_lock:
        import pymupdf

        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        try:
            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                if doc.needs_pass or not doc.is_pdf:
                    raise Invalid("Use an unlocked PDF.")
                if not 1 <= doc.page_count <= MAX_PAGES:
                    raise Invalid("Use a PDF of 1–1,000 pages.")
                title = (doc.metadata.get("title") or "").strip()[:300]
                bookmarks = {}
                for level, name, number in doc.get_toc():
                    if number > 0:
                        bookmarks.setdefault(number, []).append(
                            (level, name.strip()[:250])
                        )
                chapter = section = ""
                pages = []
                chars = 0
                for n, page in enumerate(doc, 1):
                    # A page may span several outline entries. Do not guess which applies.
                    entries = bookmarks.get(n, [])
                    for level, name in entries:
                        if level == 1:
                            chapter, section = name, ""
                        else:
                            section = name
                    ambiguous = sum(level == 1 for level, _ in entries) > 1
                    multiple = sum(level > 1 for level, _ in entries) > 1
                    text = page.get_text("text", sort=True).strip()
                    scanned = not text and use_ocr
                    if scanned:
                        text = _ocr(page)
                    chars += len(text)
                    if chars > MAX_CHARS or len(text) > 150000:
                        raise Invalid(
                            "Document text is too large. Split the PDF into smaller parts."
                        )
                    pages.append(
                        Page(
                            n,
                            text,
                            "" if ambiguous else chapter,
                            "" if ambiguous or multiple else section,
                            scanned,
                        )
                    )
                if not any(p.text for p in pages):
                    raise Invalid(
                        "No readable text found. Try English OCR for a scan or choose another PDF."
                    )
                return title, pages
        except Invalid:
            raise
        except Exception:  # noqa: BLE001 - parser messages can include document contents
            raise Invalid(
                "PDF could not be read. Check for corruption or password protection."
            ) from None


def passages(pages):
    """Use explicit headings where available. Never concatenate text across pages."""
    chapter = section = ""
    previous_outline = None
    for page in pages:
        # Repeated bookmarks are inherited from earlier pages. Only a change of
        # outline should supersede more specific headings found in the body.
        outline = (page.chapter, page.section)
        if outline != previous_outline:
            chapter, section = outline
            previous_outline = outline
        if not page.text:
            continue
        # Split at explicit chapter and section headings, retaining the source lines.
        for part in re.split(
            r"(?im)(?=^(?:chapter|section)[ \t]+\w[^\n]{0,150}$)", page.text
        ):
            part = part.strip()
            if not part:
                continue
            heading = part.splitlines()[0]
            if re.match(r"(?i)^chapter\s+\w", heading):
                chapter, section = heading, ""
            elif re.match(r"(?i)^section\s+\w", heading):
                section = heading
            spans = offsets(part)
            start = 0
            while start < len(spans):
                end = min(start + 210, len(spans))
                left = 0 if start == 0 else spans[start][0]
                right = len(part) if end == len(spans) else spans[end - 1][1]
                yield Page(
                    page.number,
                    part[left:right],
                    chapter,
                    section,
                    page.ocr,
                    left > 0 and not part[:left].rstrip().endswith((".", "!", "?")),
                )
                if end == len(spans):
                    break
                start = end - 36
