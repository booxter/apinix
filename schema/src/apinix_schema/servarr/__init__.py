from collections.abc import Callable

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..openapi import inline_references
from .collections import collections
from .discovery import discover
from .implementations import implementations


def extract(
    api: OpenAPI, version: int, release: str, get: Callable[[str], object]
) -> dict[str, object]:
    resources = collections(api, version)
    for resource in resources.values():
        if resource.get("kind") in {"provider", "specifications"}:
            resource["implementations"] = implementations(get(resource["template"]))

    return {
        "version": release,
        "sections": inline_references(api, discover(api, version)),
        "resources": inline_references(api, resources),
    }
