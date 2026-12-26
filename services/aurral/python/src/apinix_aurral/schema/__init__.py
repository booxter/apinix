"""Generate Aurral settings from captured routes."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.openapi import RequestFields
from apinix_schema.resources import identify
from apinix_schema.validation import validate

from .coverage import check_routes
from .hono import configuration
from .openapi import discover as discover


def extract(api: OpenAPI, release: str) -> dict[str, object]:
    sections, resources = configuration(RequestFields(api))
    identify(api, sections, resources)
    validate(api, sections, resources, handler_kinds=frozenset({"plugins"}))
    check_routes(api, sections, resources)
    return {"version": release, "sections": sections, "resources": resources}
