"""Local operator command. No archive transfer to the web server."""

import argparse
import os
from pathlib import Path

from prajna.validation import Invalid

from .corpus import build, locate
from .service import base


def main():
    parser = argparse.ArgumentParser(
        description="Build a private PRAJÑA UNDERSTAND index."
    )
    parser.add_argument(
        "folder",
        type=Path,
        nargs="?",
        default=Path(os.getenv("PRAJNA_THEME2_DIR", "data/theme2")),
    )
    parser.add_argument("--cases", type=Path, help="Authorised JSONL companion")
    parser.add_argument(
        "--per-folder", type=int, default=2, help="WebP sample per folder"
    )
    parser.add_argument(
        "--full", action="store_true", help="Read every WebP and up to 100000 cases"
    )
    parser.add_argument("--case-limit", type=int)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument(
        "--complete",
        action="store_true",
        help="Attest that mappings cover both archives",
    )
    parser.add_argument(
        "--allow-other-version",
        action="store_true",
        help="Explicitly allow unaudited hashes",
    )
    args = parser.parse_args()
    try:
        if args.per_folder < 1:
            raise Invalid("Choose a positive sample size or use --full.")
        folder = build(
            base() / "local",
            locate(args.folder),
            cases=args.cases,
            per_folder=0 if args.full else args.per_folder,
            case_limit=args.case_limit
            if args.case_limit is not None
            else 100000
            if args.full
            else 40,
            complete=args.complete,
            other=args.allow_other_version,
            batch=args.batch,
            progress=lambda s: print(s, flush=True),
        )
        print((folder / "ingestion.json").read_text())
        print(
            "Private index and manifest in",
            folder.name,
            "under the local UNDERSTAND directory.",
        )
    except Invalid as error:
        parser.error(str(error))
    except Exception:  # noqa: BLE001 - parser exceptions can expose source text
        parser.error(
            "Import stopped. Check ZIP integrity, companion schema, unique case IDs, model and storage."
        )


if __name__ == "__main__":
    main()
