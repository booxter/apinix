from pathlib import Path
from typing import ClassVar, override

from apinix.engine import Handler, Service
from apinix.manifest import Manifest
from apinix.reconcile import Settings
from apinix.records import indexed
from apinix.resources import HttpCollection


class Plugins(HttpCollection):
    @override
    def read(self) -> list[Settings]:
        entries = super().read()
        # GET describes each capability. PUT takes a map of enabled flags.
        for entry in entries:
            entry["capabilities"] = {
                key: item["enabled"]
                for key, item in indexed(entry["capabilities"], "key").items()
            }
        return entries


class Aurral(Service):
    handlers: ClassVar[dict[str, Handler]] = {"plugins": Plugins}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    del state
    return Aurral().run(url, {"X-Api-Key": key}, declaration, preview=preview)
