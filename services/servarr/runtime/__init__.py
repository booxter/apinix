from pathlib import Path

import httpx

from ..collections import Plan
from ..engine import Service
from ..manifest import Collection, Manifest
from .collections import ServarrCollection
from .credentials import Credentials
from .delay import plan_order


class Servarr(Service):
    def __init__(self, credentials: Credentials):
        self.credentials = credentials

    def collection(self, client: httpx.Client, model: Collection) -> ServarrCollection:
        return ServarrCollection(client, model, self.credentials)

    def plan(self, plans: list[Plan]) -> list[str]:
        self.order = plan_order(plans)
        return ["delayprofile.order"] if self.order else []

    def finish(self, client: httpx.Client) -> None:
        if self.order:
            self.order.apply(client)
        self.credentials.save()


def run(
    url: str, declaration: Manifest, key: str, preview: bool, state: Path | None
) -> tuple[list[str], list[str]]:
    service = Servarr(Credentials(state, key.encode()))
    return service.run(url, {"X-Api-Key": key}, declaration, preview)
