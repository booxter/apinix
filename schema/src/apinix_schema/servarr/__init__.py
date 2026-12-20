from openapi_pydantic.v3.v3_0 import OpenAPI

from ..openapi import inline_references
from .collections import collections
from .discovery import discover
from .lidarr import delay_fields


def extract(
    api: OpenAPI, version: int, application: str, release: str
) -> dict[str, object]:
    resources = collections(api, version)
    if application == "Lidarr" and release == "3.1.6.5079":
        delay_fields(resources["delayprofile"])
    return {
        "version": release,
        "sections": inline_references(api, discover(api, version)),
        "resources": inline_references(api, resources),
    }
