import json
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.model import Section
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import identify, section
from apinix_schema.validation import validate

from .resources import resources
from .server import discover

SECRETS = frozenset({"ConnectionString", "CertificatePassword", "Password"})


def sections(api: OpenAPI, stores: dict[str, str]) -> dict[str, Section]:
    root = "/System/Configuration"
    route = api.paths[root + "/{key}"]
    if not route.get or not route.post:
        raise ValueError("Jellyfin no longer supports named configurations")

    fields = RequestFields(api, SECRETS)
    branding = root + "/Branding"
    # Branding has its own request model to protect the splash screen path.
    result = {
        "system": section(root, fields.posted(root), {"method": "POST", "path": root}),
        "branding": section(
            "/Branding/Configuration",
            fields.posted(branding),
            {"method": "POST", "path": branding},
        ),
    }
    for name, model in stores.items():
        if name == "branding":
            continue
        settings = fields.component(model)
        settings.pop("required", None)
        path = f"{root}/{name}"
        result[name] = section(path, settings, {"method": "POST", "path": path})
    if "livetv" in result:
        result["livetv"]["lists"] = {"ListingProviders": "Id", "TunerHosts": "Id"}
    return result


def generate(
    executable: Path, release: str, stores: Path
) -> Iterator[tuple[str, dict[str, object]]]:
    api = discover(executable)
    settings = sections(api, json.loads(stores.read_bytes()))
    collections = resources(RequestFields(api, SECRETS))
    identify(api, settings, collections)
    validate(api, settings, collections, custom_writes=frozenset({"plugins"}))
    yield (
        "schema.json",
        {
            "version": release,
            "sections": settings,
            "resources": collections,
        },
    )
