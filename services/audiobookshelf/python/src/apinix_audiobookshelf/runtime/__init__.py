from pathlib import Path

from apinix.engine import Service
from apinix.manifest import Manifest


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    marker = state.with_name("restart-required") if state else None
    service = Service(restart_marker=marker)
    return service.run(
        url, {"Authorization": f"Bearer {key}"}, declaration, preview=preview
    )
