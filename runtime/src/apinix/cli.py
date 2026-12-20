import argparse
import sys
from importlib.metadata import distribution
from pathlib import Path

import httpx

from .manifest import load_manifest

ADAPTERS = distribution("apinix").entry_points.select(group="apinix.runtime")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile application settings")
    parser.add_argument("adapter", choices=sorted(ADAPTERS.names))
    parser.add_argument("--url", required=True)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--api-key-file", required=True, type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)

    try:
        declaration = load_manifest(args.schema, args.manifest)
        if declaration.sections or declaration.collections:
            key = args.api_key_file.read_text().strip()
            if not key or not key.isprintable() or not key.isascii():
                raise ValueError("Invalid API key file")
            adapter = ADAPTERS[args.adapter].load()
            changes, created = adapter.run(
                args.url, declaration, key, args.preview, args.state
            )
        else:
            changes, created = [], []
    except (OSError, TypeError, ValueError, httpx.HTTPError) as error:
        print(f"apinix: {error}", file=sys.stderr)
        return 1

    report = []
    if changes:
        action = "Would update" if args.preview else "Updated"
        report.append(f"{action} {', '.join(changes)}")
    if created:
        action = "Would create" if args.preview else "Created"
        report.append(f"{action} {', '.join(created)}")
    print("\n".join(report) or "No changes")
    return 0
