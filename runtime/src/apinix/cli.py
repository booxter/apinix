import argparse
import sys
from pathlib import Path

import httpx

from .client import SettingsResource
from .manifest import load_sections
from .reconcile import reconcile


def run(
    url: str, schema: Path, manifest: Path, key_file: Path, preview: bool
) -> list[str]:
    endpoint = httpx.URL(url)
    if endpoint.scheme != "https" and endpoint.host not in {
        "127.0.0.1",
        "::1",
        "localhost",
    }:
        raise ValueError("Plain HTTP requires a loopback endpoint")

    sections = load_sections(schema, manifest)
    if not sections:
        return []

    key = key_file.read_text().strip()
    if not key or not key.isprintable() or not key.isascii():
        raise ValueError("Invalid API key file")

    # The service can start before its API accepts connections.
    # Retry connection failures only, never replay an ambiguous PUT.
    changes: list[str] = []
    with httpx.Client(
        base_url=endpoint,
        headers={"X-Api-Key": key},
        transport=httpx.HTTPTransport(retries=7),
        timeout=30,
    ) as client:
        for section in sections:
            resource = SettingsResource(client, section.path)
            try:
                fields = reconcile(resource, section.desired, preview=preview)
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{section.name}: {error}") from error
            changes.extend(f"{section.name}.{field}" for field in fields)
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile application settings")
    parser.add_argument("--url", required=True)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--api-key-file", required=True, type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)

    try:
        changed = run(
            args.url, args.schema, args.manifest, args.api_key_file, args.preview
        )
    except (OSError, TypeError, ValueError, httpx.HTTPError) as error:
        print(f"apinix: {error}", file=sys.stderr)
        return 1

    if changed:
        action = "Would update" if args.preview else "Updated"
        print(f"{action} {', '.join(changed)}")
    else:
        print("No changes")
    return 0
