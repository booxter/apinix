from pathlib import Path
from typing import ClassVar, override

from apinix.engine import Adapter, Service
from apinix.manifest import Manifest
from apinix.reconcile import Settings
from apinix.resources import HttpCollection

from .libraries import Libraries


class Users(HttpCollection):
    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        # UserController processes list changes only inside its permissions block.
        if current and {"librariesAccessible", "itemTagsSelected"} & fields.keys():
            fields = {"permissions": {}, **fields}
        super().write(current, fields)


class Audiobookshelf(Service):
    adapters: ClassVar[dict[str, Adapter]] = {"libraries": Libraries, "users": Users}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    marker = state.with_name("restart-required") if state else None
    service = Audiobookshelf(restart_marker=marker)
    return service.run(
        url, {"Authorization": f"Bearer {key}"}, declaration, preview=preview
    )
