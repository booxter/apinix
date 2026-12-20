import json
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection
from apinix_schema.documents import versioned
from apinix_schema.openapi import inline_references
from apinix_schema.resources import identify
from apinix_schema.validation import validate
from apinix_servarr.shared import ADAPTERS, VARIANTS

from .collections import COLLECTIONS, collections
from .discovery import discover
from .implementations import implementations
from .profiles import profile_choices, protocols


def provider_template(resource: Collection, data: object) -> None:
    resource["implementations"] = implementations(data)


def profile_template(resource: Collection, data: object) -> None:
    resource["choices"] = profile_choices(data)


def delay_template(resource: Collection, data: object) -> None:
    resource["examples"] = {"items": protocols(data)}


TEMPLATES = {
    **dict.fromkeys(VARIANTS, provider_template),
    "profile": profile_template,
    "delay": delay_template,
}


def discover_templates(
    api: OpenAPI,
    version: int,
    resources: dict[str, Collection],
    templates: dict[str, object],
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
        extract_template = TEMPLATES.get(resource.get("kind", ""))
        if not extract_template:
            raise ValueError(f"Unclassified template: {path}")
        extract_template(resource, templates[path])


def extract(
    api: OpenAPI, version: int, release: str, templates: dict[str, object]
) -> dict[str, object]:
    resources = collections(api, version)
    discover_templates(api, version, resources, templates)
    sections = discover(api, version)
    identify(api, sections, resources)
    validate(api, sections, resources, adapters=ADAPTERS)
    return {
        "version": release,
        "sections": inline_references(api, sections),
        "resources": inline_references(api, resources),
    }


def translate(source: Path) -> Iterator[tuple[str, dict[str, object]]]:
    for version, directory, api in versioned(source):
        templates = json.loads((directory / "templates.json").read_bytes())
        yield f"{directory.name}.json", extract(api, version, source.name, templates)
