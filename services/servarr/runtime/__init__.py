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
        if model.kind not in (None, "profile", "provider", "specifications"):
            raise ValueError(f"{model.name}: unsupported adapter {model.kind}")
        if model.kind in ("provider", "specifications") and not model.variant:
            raise ValueError(f"{model.name}: missing variant definition")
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

    @override
    def finalizers(self, plans: list[Plan], /) -> Finalizers:
        order = plan_order(plans)
        return {"delayprofile.order": order.apply} if order else {}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    service = Servarr(Credentials(state, key.encode()))
    return service.run(url, {"X-Api-Key": key}, declaration, preview=preview)
