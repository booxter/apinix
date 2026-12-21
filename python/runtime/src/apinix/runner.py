"""Shared reconciliation entry point for installed adapters."""

from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from .manifest import Manifest

ADAPTERS = entry_points(group="apinix.runtime")


@dataclass(frozen=True)
class Target:
    adapter: str
    url: str
    api_key_file: Path
    state: Path | None

    def api_key(self) -> str:
        key = self.api_key_file.read_text().strip()
        if not key or not key.isprintable() or not key.isascii():
            raise ValueError("Invalid API key file")
        return key

    def reconcile(
        self, declaration: Manifest, *, preview: bool
    ) -> tuple[list[str], list[str]]:
        if not declaration.sections and not declaration.collections:
            return [], []
        adapter = ADAPTERS[self.adapter].load()
        return adapter.run(
            self.url, declaration, self.api_key(), self.state, preview=preview
        )
