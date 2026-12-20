from pathlib import Path

import httpx

from ..client import connect, retry_read
from ..collections import plan_collections
from ..manifest import Manifest
from ..reconcile import reconcile
from .client import SettingsResource
from .collections import ServarrCollection
from .credentials import Credentials
from .delay import plan_order


def run(
    url: str,
    declaration: Manifest,
    key: str,
    preview: bool,
    state: Path | None,
) -> tuple[list[str], list[str]]:
    changes: list[str] = []
    with connect(url, {"X-Api-Key": key}) as client:
        credentials = Credentials(state, key.encode())
        plans = retry_read(
            lambda: plan_collections(
                [
                    ServarrCollection(client, model, credentials)
                    for model in declaration.collections
                ]
            )
        )
        order = plan_order(plans)
        for section in declaration.sections:
            resource = SettingsResource(client, section.path)
            try:
                fields = reconcile(resource, section.desired, preview=preview)
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{section.name}: {error}") from error
            changes.extend(f"{section.name}.{field}" for field in fields)

        if not preview:
            for plan in plans:
                plan.apply()
            if order:
                order.apply(client)
            credentials.save()
        if order:
            changes.append("delayprofile.order")

    created: list[str] = []
    for plan in plans:
        for change in plan.changes:
            labels = created if change.identifier is None else changes
            labels.append(f"{plan.resource.model.name}.{change.key}")

    return changes, created
