from openapi_pydantic.v3.v3_0 import OpenAPI

from ..openapi import inline_references
from .collections import collections
from .discovery import discover


def extract(api: OpenAPI, version: int, release: str) -> dict[str, object]:
    resources = collections(api, version)
    return {
        "version": release,
        "sections": inline_references(api, discover(api, version)),
        "resources": inline_references(api, resources),
    }
