"""Generate Aurral settings from captured routes."""

from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.openapi import RequestFields
from apinix_schema.resources import identify
from apinix_schema.validation import validate

from . import express, hono
from .coverage import check_routes
from .openapi import discover

ROUTERS = {"express": express, "hono": hono}


def translate(
    source: Path, *, implementation: str
) -> Iterator[tuple[str, dict[str, object]]]:
    api = OpenAPI.model_validate(discover(source, source.name, implementation))
    router = ROUTERS[implementation]
    sections, resources = router.configuration(RequestFields(api), source)
    identify(api, sections, resources)
    validate(api, sections, resources, adapters=frozenset({"plugins"}))
    check_routes(api, sections, resources)
    yield (
        "schema.json",
        {"version": source.name, "sections": sections, "resources": resources},
    )
