from pathlib import Path
from typing import override

import httpx

from apinix.engine import Service
from apinix.manifest import Collection, Manifest
from apinix.resources import HttpCollection

from .auth import authorization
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
    return Jellyfin().run(
        url, {"Authorization": authorization(key)}, declaration, preview=preview
    )
