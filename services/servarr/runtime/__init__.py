from pathlib import Path
from typing import override

import httpx

from ..collections import Plan
from ..engine import Finalizers, Service
from ..manifest import Collection, Manifest
from ..masked import Credentials
from .collections import DelayProfiles, Profiles, ServarrCollection
from .delay import plan_order
from .providers import check_field, tracker_templates


class Servarr(Service):
    @override
    def collection(self, client: httpx.Client, model: Collection) -> ServarrCollection:
        if model.kind == "profile":
            return Profiles(client, model)
        if model.kind == "delay":
            return DelayProfiles(client, model)
        if model.kind not in (None, "provider", "specifications", "indexer"):
            raise ValueError(f"{model.name}: unsupported adapter {model.kind}")
        if model.kind and not model.variant:
            raise ValueError(f"{model.name}: missing variant definition")
        return ServarrCollection(
            client,
            model,
            credentials=self.credentials,
            narrow=tracker_templates if model.kind == "indexer" else None,
            check_field=check_field,
        )

    @override
    def finalizers(self, plans: list[Plan], /) -> Finalizers:
        order = plan_order(plans)
        if order is None:
            return {}
        return {f"{order.plan.resource.model.name}.order": order.apply}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    service = Servarr(Credentials(state, key.encode()))
    return service.run(url, {"X-Api-Key": key}, declaration, preview=preview)
