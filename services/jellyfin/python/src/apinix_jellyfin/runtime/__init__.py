from pathlib import Path
from typing import ClassVar

from apinix.engine import Handler, Service
from apinix.manifest import Manifest

from .auth import authorization
from .plugins import Plugins, ScheduledTasks


class Jellyfin(Service):
    handlers: ClassVar[dict[str, Handler]] = {
        "plugins": Plugins,
        "scheduledTasks": ScheduledTasks,
    }


def version_probe(_api: int | None, _key: str) -> tuple[str, str, dict[str, str]]:
    return "/System/Info/Public", "Version", {}


def run(
    url: str, declaration: Manifest, key: str, _state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    return Jellyfin().run(
        url, {"Authorization": authorization(key)}, declaration, preview=preview
    )
