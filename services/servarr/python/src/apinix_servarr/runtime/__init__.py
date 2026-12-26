from functools import partial
from pathlib import Path
from typing import ClassVar, override

from apinix.collections import Plan
from apinix.engine import Finalizers, Handler, Service
from apinix.manifest import Manifest
from apinix.masked import Credentials
from apinix.resources import HttpCollection

from .collections import Profiles
from .delay import DelayProfiles, plan_order
from .providers import Providers, check_field, tracker_templates


class Servarr(Service):
    handlers: ClassVar[dict[str, Handler]] = {
        "profile": Profiles,
        "delay": DelayProfiles,
        "provider": partial(Providers, check_field=check_field),
        "specifications": partial(HttpCollection, check_field=check_field),
        "indexer": partial(
            HttpCollection, check_field=check_field, narrow=tracker_templates
        ),
    }

    @override
    def finalizers(self, plans: list[Plan], /) -> Finalizers:
        return plan_order(plans)


def version_probe(api: int | None, key: str) -> tuple[str, str, dict[str, str]]:
    return f"/api/v{api}/system/status", "version", {"X-Api-Key": key}


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    service = Servarr(Credentials(state, key.encode()))
    return service.run(url, {"X-Api-Key": key}, declaration, preview=preview)
