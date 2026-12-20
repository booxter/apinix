import argparse
import json
import sys
from pathlib import Path

import httpx
from jsonschema import Draft7Validator

from .client import SettingsResource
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

    model = json.loads(schema.read_bytes())
    if not isinstance(model, dict) or not isinstance(model.get("settings"), dict):
        raise TypeError("Missing settings schema")
    path = model.get("path")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError("Expected an API path relative to the endpoint")
    desired = json.loads(manifest.read_bytes())
    if not Draft7Validator(model["settings"]).is_valid(desired):
        raise ValueError("Manifest does not match the settings schema")

    key = key_file.read_text().strip()
    if not key or not key.isprintable() or not key.isascii():
        raise ValueError("Invalid API key file")

    # Radarr accepts connections shortly after its systemd unit starts.
    # Retry connection failures only, never replay an ambiguous PUT.
    with httpx.Client(
        base_url=endpoint,
        headers={"X-Api-Key": key},
        transport=httpx.HTTPTransport(retries=7),
        timeout=30,
    ) as client:
        return reconcile(SettingsResource(client, path), desired, preview=preview)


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
