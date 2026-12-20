from pathlib import Path

from apinix.engine import Service
from apinix.manifest import Manifest


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    del state
    return Service().run(url, {"X-Api-Key": key}, declaration, preview=preview)
