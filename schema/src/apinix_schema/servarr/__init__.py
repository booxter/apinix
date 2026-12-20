from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..openapi import inline_references
from .collections import collections
from .discovery import discover, specifications
from .lidarr import delay_fields


def extract(
    source: Path, application: str, release: str
) -> Iterator[tuple[int, dict[str, object]]]:
    for version, path in specifications(source, application).items():
        api = OpenAPI.model_validate_json(path.read_bytes())
        resources = collections(api, version)
        if application == "Lidarr" and release == "3.1.6.5079":
            delay_fields(resources["delayprofile"])
        yield (
            version,
            {
                "version": release,
                "sections": inline_references(api, discover(api, version)),
                "resources": inline_references(api, resources),
            },
        )
