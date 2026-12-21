from pathlib import Path
from typing import ClassVar

from apinix.engine import Adapter, Service
from apinix.manifest import Manifest

from .auth import authorization
from .plugins import Plugins


class Jellyfin(Service):
    adapters: ClassVar[dict[str, Adapter]] = {"plugins": Plugins}


def version_probe(_api: int | None, _key: str) -> tuple[str, str, dict[str, str]]:
    return "/System/Info/Public", "Version", {}


def run(
    url: str, declaration: Manifest, key: str, _state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    return Jellyfin().run(
        url, {"Authorization": authorization(key)}, declaration, preview=preview
    )
