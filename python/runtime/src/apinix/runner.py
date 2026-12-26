"""Shared reconciliation entry point for installed service families."""

import os
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import entry_points
from pathlib import Path

import httpx

from .client import connect
from .manifest import Manifest, private_errors

RUNTIMES = entry_points(group="apinix.runtime")


def state_directory(service: str, url: str) -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    instance = sha256(str(httpx.URL(url)).rstrip("/").encode()).hexdigest()[:16]
    return root / "apinix" / service / instance


@dataclass(frozen=True)
class Target:
    family: str
    url: str
    api_key_file: Path
    state: Path | None

    def api_key(self) -> str:
        key = self.api_key_file.read_text().strip()
        if not key or not key.isprintable() or not key.isascii():
            raise ValueError("Invalid API key file")
        return key

    def detect_version(self, api: int | None) -> str:
        probe = getattr(RUNTIMES[self.family].load(), "version_probe", None)
        if probe is None:
            raise ValueError("Version detection unavailable. Use --package-version.")
        path, field, headers = probe(api, self.api_key())
        with connect(self.url, headers) as client:
            data = client.get(path).raise_for_status().json()
        version = data.get(field) if isinstance(data, dict) else None
        if not isinstance(version, str) or not version.strip():
            raise ValueError("Server did not report a version")
        return version

    def reconcile(
        self, declaration: Manifest, *, preview: bool
    ) -> tuple[list[str], list[str]]:
        if not declaration.sections and not declaration.collections:
            return [], []
        private = any(
            collection.private for collection in declaration.collections
        ) or any(section.private for section in declaration.sections)
        guard = private_errors("Private reconciliation failed")
        with guard if private else nullcontext():
            runtime = RUNTIMES[self.family].load()
            return runtime.run(
                self.url, declaration, self.api_key(), self.state, preview=preview
            )
