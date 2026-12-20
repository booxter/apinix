from pathlib import Path

import httpx

from ..engine import Service
from ..manifest import Collection, Manifest
from ..resources import HttpCollection
from .plugins import Plugins
from .users import Users


class Jellyfin(Service):
    def collection(self, client: httpx.Client, model: Collection) -> HttpCollection:
        adapter = {"plugins": Plugins, "views": Users}.get(
            model.kind or "", HttpCollection
        )
        return adapter(client, model)


def run(
    url: str, declaration: Manifest, key: str, preview: bool, state: Path | None
) -> tuple[list[str], list[str]]:
    if '"' in key or "\\" in key:
        raise ValueError("Invalid Jellyfin API key")
    authorization = (
        'MediaBrowser Client="Apinix", Device="NixOS", DeviceId="apinix", '
        f'Version="1", Token="{key}"'
    )
    return Jellyfin().run(url, {"Authorization": authorization}, declaration, preview)
