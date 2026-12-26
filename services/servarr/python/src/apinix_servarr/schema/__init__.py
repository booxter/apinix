from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection
from apinix_schema.openapi import (
    array_item,
    inline_references,
    response_media,
    response_model,
)
from apinix_schema.resources import identify
from apinix_schema.validation import validate
from apinix_servarr.shared import HANDLER_KINDS, VARIANTS

from .collections import COLLECTIONS, collections
from .discovery import discover as discover_sections
from .inventories import category_choices, language_choices
from .openapi import discover as discover
from .profiles import profile_choices, protocols
from .templates import fields_by_implementation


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
        kind = resource.get("kind")
        if kind in VARIANTS:
            item = array_item(api, response_model(api, route.get))
            if (
                name in {"importlist", "indexer"}
                and not api.paths[f"{prefix}{name}/action/{{name}}"].post
            ):
                raise ValueError(f"Missing {name} action endpoint")
            resource["fieldsByImplementation"] = fields_by_implementation(
                item.model_dump(by_alias=True, exclude_unset=True), resource=name
            )
        elif kind == "profile":
            resource["choices"] = profile_choices(response_media(route.get).example)
        elif kind == "delay":
            items = protocols(response_media(route.get).example)
            resource["examples"] = {"items": items}
        else:
            raise ValueError(f"Unclassified template: {path}")


def extract(api: OpenAPI, release: str, version: int) -> dict[str, object]:
    resources = collections(api, version)
    discover_templates(api, version, resources)
    sections = discover_sections(api, version)
    language_choices(api, version, sections, resources)
    category_choices(api, version, resources)
    identify(api, sections, resources)
    validate(api, sections, resources, handler_kinds=HANDLER_KINDS)
    return {
        "version": release,
        "sections": inline_references(api, sections),
        "resources": inline_references(api, resources),
    }
