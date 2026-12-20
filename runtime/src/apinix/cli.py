import argparse
import sys
from pathlib import Path

import httpx

from .servarr import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile application settings")
    parser.add_argument("--url", required=True)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--api-key-file", required=True, type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)

    try:
        report = run(
            args.url,
            args.schema,
            args.manifest,
            args.api_key_file,
            args.preview,
            args.state,
        )
    except (OSError, TypeError, ValueError, httpx.HTTPError) as error:
        print(f"apinix: {error}", file=sys.stderr)
        return 1

    print("\n".join(report) or "No changes")
    return 0
