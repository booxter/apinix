from pathlib import Path

import httpx

from ..client import connect, retry_read
from ..manifest import load_manifest
from ..reconcile import reconcile
from .client import SettingsResource
from .collections import plan_collections
from .credentials import Credentials


def run(
    url: str,
    schema: Path,
    manifest: Path,
    key_file: Path,
    preview: bool,
    state: Path | None,
) -> list[str]:
    declaration = load_manifest(schema, manifest)
    if not declaration.sections and not declaration.collections:
        return []

    key = key_file.read_text().strip()
    if not key or not key.isprintable() or not key.isascii():
        raise ValueError("Invalid API key file")

    changes: list[str] = []
    with connect(url, {"X-Api-Key": key}) as client:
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
