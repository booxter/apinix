from pathlib import Path
from typing import ClassVar

from apinix.engine import Adapter, Service
from apinix.manifest import Manifest

from .libraries import Libraries


class Audiobookshelf(Service):
    adapters: ClassVar[dict[str, Adapter]] = {"libraries": Libraries}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    marker = state.with_name("restart-required") if state else None
    service = Audiobookshelf(restart_marker=marker)
    return service.run(
        url, {"Authorization": f"Bearer {key}"}, declaration, preview=preview
    )
