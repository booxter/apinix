from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import httpx

from ..client import connect, retry_read
from ..collections import CollectionResource, apply_plans, plan_collections
from ..manifest import Collection, Manifest, Section
from ..reconcile import Settings, reconcile
from ..records import mapping, merge_lists
from .libraries import Libraries
from .plugins import Plugins
from .resources import ApiKeys, Devices, ScheduledTasks
from .users import Users

COLLECTIONS: dict[str, Callable[[httpx.Client, Collection], CollectionResource]] = {
    "plugins": Plugins,
    "apiKeys": ApiKeys,
    "devices": Devices,
    "scheduledTasks": ScheduledTasks,
    "libraries": Libraries,
    "users": Users,
}


PREPARE = {
    "livetv": partial(
        merge_lists, identities={"ListingProviders": "Id", "TunerHosts": "Id"}
    ),
}


@dataclass
class Configuration:
    client: httpx.Client
    section: Section

    def read(self) -> Settings:
        response = retry_read(
            lambda: self.client.get(self.section.path).raise_for_status()
        )
        return mapping(response.json(), self.section.name)

    def write(self, settings: Settings) -> None:
        path = self.section.write_path or self.section.path
        self.client.post(path, json=settings).raise_for_status()


def run(
    url: str, declaration: Manifest, key: str, preview: bool, state: Path | None
) -> tuple[list[str], list[str]]:
    if '"' in key or "\\" in key:
        raise ValueError("Invalid Jellyfin API key")
    authorization = (
        'MediaBrowser Client="Apinix", Device="NixOS", DeviceId="apinix", '
        f'Version="1", Token="{key}"'
    )
    changes: list[str] = []
    with connect(url, {"Authorization": authorization}) as client:
        plans = retry_read(
            lambda: plan_collections(
                COLLECTIONS[model.name](client, model)
                for model in declaration.collections
            )
        )
        for section in declaration.sections:
            resource = Configuration(client, section)
            fields = reconcile(
                resource,
                section.desired,
                preview=preview,
                prepare=PREPARE.get(section.name),
            )
            changes.extend(f"{section.name}.{field}" for field in fields)
        updated, created = apply_plans(plans, preview=preview)
    return changes + updated, created
