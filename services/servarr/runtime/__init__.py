from pathlib import Path

import httpx

from ..collections import Plan
from ..engine import Service
from ..manifest import Collection, Manifest
from ..masked import Credentials
from .collections import DelayProfiles, Profiles, ServarrCollection
from .delay import plan_order
from .providers import check_field, tracker_templates


class Servarr(Service):
    def __init__(self, credentials: Credentials):
        self.credentials = credentials

    def collection(self, client: httpx.Client, model: Collection) -> ServarrCollection:
        if model.kind == "profile":
            return Profiles(client, model)
        if model.name == "delayprofile":
            return DelayProfiles(client, model)
        return ServarrCollection(
            client,
            model,
            credentials=self.credentials,
            narrow=tracker_templates if model.name == "indexer" else None,
            check_field=check_field,
        )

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
