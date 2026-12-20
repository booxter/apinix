from pathlib import Path
from typing import override

import httpx

from ..engine import Service
from ..manifest import Collection, Manifest
from ..resources import HttpCollection
from .plugins import Plugins


class Jellyfin(Service):
    @override
    def collection(self, client: httpx.Client, model: Collection) -> HttpCollection:
        if model.kind == "plugins":
            return Plugins(client, model)
        return super().collection(client, model)


def run(
    url: str, declaration: Manifest, key: str, _state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    if '"' in key or "\\" in key:
        raise ValueError("Invalid Jellyfin API key")
    authorization = (
        'MediaBrowser Client="Apinix", Device="NixOS", DeviceId="apinix", '
        f'Version="1", Token="{key}"'
    )
    return Jellyfin().run(
        url, {"Authorization": authorization}, declaration, preview=preview
    )
