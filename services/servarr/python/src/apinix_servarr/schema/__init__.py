from openapi_pydantic.v3.v3_0 import OpenAPI
from pydantic import TypeAdapter

from apinix_core.model import Collection
from apinix_schema.openapi import inline_references
from apinix_schema.resources import identify
from apinix_schema.validation import validate
from apinix_servarr.shared import ADAPTERS, VARIANTS

from .collections import COLLECTIONS, collections
from .discovery import discover as discover_sections
from .implementations import implementations
from .openapi import discover as discover


def discover_templates(
    api: OpenAPI,
    version: int,
    resources: dict[str, Collection],
) -> None:
    prefix = f"/api/v{version}/"
    for path, route in api.paths.items():
        if not path.startswith(prefix) or not path.endswith("/schema") or not route.get:
            continue

        name = path.removeprefix(prefix).removesuffix("/schema")
        resource = resources.get(name)
        if resource is None:
            raise ValueError(f"Missing resource for template: {path}")
        if COLLECTIONS[name].defaults_only:
            continue
        metadata = route.get.model_extra or {}
        kind = resource.get("kind")
        if kind in VARIANTS:
            resource["implementations"] = implementations(
                metadata["x-apinix-field-schemas"]
            )
        elif kind == "profile":
            resource["choices"] = TypeAdapter(dict[str, list[str]]).validate_python(
                metadata["x-apinix-profile-choices"], strict=True
            )
        elif kind == "delay":
            items = TypeAdapter(list[dict[str, str]]).validate_python(
                metadata["x-apinix-protocols"], strict=True
            )
            resource["examples"] = {"items": items}
        else:
            raise ValueError(f"Unclassified template: {path}")


def extract(api: OpenAPI, release: str, version: int) -> dict[str, object]:
    resources = collections(api, version)
    discover_templates(api, version, resources)
    sections = discover_sections(api, version)
    identify(api, sections, resources)
    validate(api, sections, resources, adapters=ADAPTERS)
    return {
        "version": release,
        "sections": inline_references(api, sections),
        "resources": inline_references(api, resources),
    }
