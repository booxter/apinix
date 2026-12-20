from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .collections import collections
from .discovery import discover, specifications


def extract(
    source: Path, application: str, release: str
) -> Iterator[tuple[int, dict[str, object]]]:
    for version, path in specifications(source, application).items():
        api = OpenAPI.model_validate_json(path.read_bytes())
        yield (
            version,
            {
                "version": release,
                "sections": discover(api, version),
                "resources": collections(api, version),
            },
        )
