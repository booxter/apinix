from pathlib import Path
from typing import override

import httpx

from apinix.collections import Plan
from apinix.engine import Finalizers, Service
from apinix.manifest import Collection, Manifest
from apinix.masked import Credentials
from apinix.resources import HttpCollection
from apinix_servarr.shared import VARIANTS

from .collections import Profiles
from .delay import DelayProfiles, plan_order
from .providers import check_field, tracker_templates


class Servarr(Service):
    @override
    def collection(self, client: httpx.Client, model: Collection) -> HttpCollection:
        if model.kind == "profile":
            return Profiles(client, model)
        if model.kind == "delay":
            return DelayProfiles(client, model)
        if model.kind is not None and model.kind not in VARIANTS:
            raise ValueError(f"{model.name}: unsupported adapter {model.kind}")
        if model.kind and not model.variant:
            raise ValueError(f"{model.name}: missing variant definition")
        return HttpCollection(
            client,
            model,
            credentials=self.credentials,
            narrow=tracker_templates if model.kind == "indexer" else None,
            check_field=check_field,
        )

    @override
    def finalizers(self, plans: list[Plan], /) -> Finalizers:
        return plan_order(plans)


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    service = Servarr(Credentials(state, key.encode()))
    return service.run(url, {"X-Api-Key": key}, declaration, preview=preview)
