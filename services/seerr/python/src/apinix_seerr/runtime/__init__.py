from pathlib import Path
from typing import ClassVar, override

import httpx

from apinix.engine import Handler, Service
from apinix.manifest import Manifest

from .connections import Connections
from .libraries import Libraries
from .rules import OverrideRules


def configure_csrf(client: httpx.Client) -> None:
    def csrf(request: httpx.Request) -> None:
        token = client.cookies.get("XSRF-TOKEN")
        if request.method == "GET" or not token:
            return
        if "_csrf=" not in request.headers.get("cookie", ""):
            raise ValueError("Seerr CSRF protection requires an HTTPS URL")
        request.headers["X-XSRF-TOKEN"] = token

    client.event_hooks["request"].append(csrf)


class Seerr(Service):
    handlers: ClassVar[dict[str, Handler]] = {
        "connection": Connections,
        "library": Libraries,
        "overrideRule": OverrideRules,
    }

    @override
    def configure_client(self, client: httpx.Client) -> None:
        configure_csrf(client)


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    service = Seerr(
        restart_marker=state.with_name("restart-required") if state else None
    )
    return service.run(url, {"X-Api-Key": key}, declaration, preview=preview)
