"""Never extract to disk. Bound archive, member and decompression costs."""

import hashlib
import stat
import zipfile
from io import BytesIO
from pathlib import PurePosixPath

from prajna.validation import Invalid

from .cohort import ARCHIVES, Cohort, check
from .documents import document
from .tables import read_csv

LIMIT = 24 * 1024**2


def members(z, fmt):
    ext = {"CSV": ".csv", "C-CDA": ".xml"}.get(fmt, ".json")
    files = []
    names = set()
    total = 0
    check(len(z.infolist()) <= 1000, "Too many ZIP members.")
    for item in z.infolist():
        name = item.filename
        path = PurePosixPath(name)
        check(
            not path.is_absolute()
            and ".." not in path.parts
            and ":" not in name
            and "\\" not in name
            and item.orig_filename == name
            and not stat.S_ISLNK(item.external_attr >> 16)
            and not item.flag_bits & 1
            and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
            "Unsafe ZIP member or unsupported compression.",
        )
        if item.is_dir():
            continue
        total += item.file_size
        check(
            total <= 512 * 1024**2
            and item.file_size <= (80 if fmt == "CSV" else 32) * 1024**2
            and item.file_size <= 200 * max(item.compress_size, 1),
            "ZIP expansion exceeds the safe limits.",
        )
        check(
            path.suffix.lower() == ext and name.casefold() not in names,
            "Wrong archive format or duplicate member.",
        )
        names.add(name.casefold())
        files.append(item)
    check(files, "Empty archive.")
    return files


def batches(raw, fmt):
    check(
        isinstance(fmt, str) and fmt in ARCHIVES and 0 < len(raw) <= LIMIT,
        "Select one supported ZIP up to 24 MiB.",
    )
    try:
        with zipfile.ZipFile(BytesIO(raw)) as z:
            files = members(z, fmt)
            c = Cohort(fmt, hashlib.sha256(raw).hexdigest(), len(raw), len(files))
            if fmt == "CSV":
                for _ in read_csv(z, files, c):
                    yield {"progress": f"{c.records:,} CSV rows inspected"}
            else:
                for i, m in enumerate(files):
                    document(z.read(m), c, i)
                    if (i + 1) % 8 == 0:
                        yield {
                            "progress": f"{i + 1} of {len(files)} documents inspected"
                        }
        c.seen.clear()
        c.table()
        yield c
    except Invalid:
        raise
    except Exception:  # noqa: BLE001
        # Decoder messages and member paths may include direct identifiers.
        raise Invalid(
            "Could not validate this ZIP. Check its format and integrity."
        ) from None


def ingest(raw, fmt):
    for result in batches(raw, fmt):
        if isinstance(result, Cohort):
            return result
