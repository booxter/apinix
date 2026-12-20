import argparse
import sys
from pathlib import Path

import httpx

from .client import SettingsResource, retry_read
from .collections import plan_collections
from .credentials import Credentials
from .manifest import load_manifest
from .reconcile import reconcile


def run(
    url: str,
    schema: Path,
    manifest: Path,
    key_file: Path,
    preview: bool,
    state: Path | None,
) -> list[str]:
    endpoint = httpx.URL(url)
    if endpoint.scheme != "https" and endpoint.host not in {
        "127.0.0.1",
        "::1",
        "localhost",
    }:
        raise ValueError("Plain HTTP requires a loopback endpoint")

    declaration = load_manifest(schema, manifest)
    if not declaration.sections and not declaration.collections:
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
        credentials = Credentials(state, key.encode())
        plans = retry_read(
            lambda: plan_collections(client, declaration.collections, credentials)
        )
        for section in declaration.sections:
            resource = SettingsResource(client, section.path)
            try:
                fields = reconcile(resource, section.desired, preview=preview)
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{section.name}: {error}") from error
            changes.extend(f"{section.name}.{field}" for field in fields)

        if not preview:
            for plan in plans:
                plan.apply(client)
            credentials.save()

    created: list[str] = []
    for plan in plans:
        for change in plan.changes:
            labels = created if change.identifier is None else changes
            labels.append(f"{plan.collection.name}.{change.key}")

    report = []
    if changes:
        action = "Would update" if preview else "Updated"
        report.append(f"{action} {', '.join(changes)}")
    if created:
        action = "Would create" if preview else "Created"
        report.append(f"{action} {', '.join(created)}")
    return report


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
