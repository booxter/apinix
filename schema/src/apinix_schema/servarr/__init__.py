from collections.abc import Callable, Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..model import Collection
from ..openapi import inline_references
from ..swagger import documents
from ..validation import validate
from .collections import DEPRECATED, collections
from .discovery import discover
from .implementations import implementations
from .profiles import profile_choices, protocols
from .server import serve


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
        # Prowlarr's sync profile template only repeats ordinary defaults.
        if name in DEPRECATED or name == "appprofile":
            continue

        resource = resources.get(name)
        if resource is None:
            raise ValueError(f"Missing resource for template: {path}")
        if resource.get("kind") in {"provider", "specifications"}:
            templates = implementations(get(path))
            targets = {
                str(field["reference"])
                for fields in templates.values()
                for field in fields.values()
                if "reference" in field
            }
            if missing := targets - resources.keys():
                raise ValueError(
                    f"{path}: missing reference targets: {sorted(missing)}"
                )
            resource["implementations"] = templates
        elif resource.get("kind") == "profile":
            resource["choices"] = profile_choices(get(path))
        elif name == "delayprofile":
            resource["protocols"] = protocols(get(path))
        else:
            raise ValueError(f"Unclassified template: {path}")


def extract(
    api: OpenAPI, version: int, release: str, get: Callable[[str], object]
) -> dict[str, object]:
    resources = collections(api, version)
    discover_templates(api, version, resources, get)
    sections = discover(api, version)
    validate(api, sections, resources)
    return {
        "version": release,
        "sections": inline_references(api, sections),
        "resources": inline_references(api, resources),
    }


def generate(
    assembly: Path, executable: Path, release: str
) -> Iterator[tuple[str, dict[str, object]]]:
    apis = list(documents(assembly))
    with serve(executable) as server:
        for version, api in apis:
            yield f"v{version}.json", extract(api, version, release, server.get)
