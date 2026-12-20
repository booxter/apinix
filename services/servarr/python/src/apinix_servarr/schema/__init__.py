from collections.abc import Callable, Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.model import Collection
from apinix_schema.openapi import inline_references
from apinix_schema.resources import identify
from apinix_schema.validation import validate
from apinix_servarr.shared import ADAPTERS, VARIANTS

from .collections import COLLECTIONS, DEPRECATED, collections
from .discovery import discover
from .implementations import implementations
from .profiles import profile_choices, protocols
from .server import serve
from .swagger import documents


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
    get: Callable[[str], object],
) -> None:
    prefix = f"/api/v{version}/"
    for path, route in api.paths.items():
        if not path.startswith(prefix) or not path.endswith("/schema") or not route.get:
            continue

        name = path.removeprefix(prefix).removesuffix("/schema")
        if name in DEPRECATED:
            continue
        resource = resources.get(name)
        if resource is None:
            raise ValueError(f"Missing resource for template: {path}")
        if COLLECTIONS[name].defaults_only:
            continue
        extract_template = TEMPLATES.get(resource.get("kind", ""))
        if not extract_template:
            raise ValueError(f"Unclassified template: {path}")
        extract_template(resource, get(path))


def extract(
    api: OpenAPI, version: int, release: str, get: Callable[[str], object]
) -> dict[str, object]:
    resources = collections(api, version)
    discover_templates(api, version, resources, get)
    sections = discover(api, version)
    identify(api, sections, resources)
    validate(api, sections, resources, adapters=ADAPTERS)
    return {
        "version": release,
        "sections": inline_references(api, sections),
        "resources": inline_references(api, resources),
    }


def generate(
    executable: Path, release: str, assembly: Path
) -> Iterator[tuple[str, dict[str, object]]]:
    apis = list(documents(assembly))
    with serve(executable) as server:
        for version, api in apis:
            yield f"v{version}.json", extract(api, version, release, server.get)
