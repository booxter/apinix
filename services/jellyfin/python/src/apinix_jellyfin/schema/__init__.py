import json
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Section
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import identify, section
from apinix_schema.validation import validate

from .resources import resources
from .server import discover

# Jellyfin publishes these credentials as ordinary strings. Until they carry
# format: password, require files for these exact properties to avoid store leaks.
SECRETS = frozenset(
    {
        ("CustomDatabaseOptions", "ConnectionString"),
        ("NetworkConfiguration", "CertificatePassword"),
        ("ListingsProviderInfo", "Password"),
    }
)


ROOT = "/System/Configuration"
# Branding uses a dedicated request model to protect the splash screen path.
SECTIONS = {
    "system": (ROOT, ROOT),
    "branding": ("/Branding/Configuration", ROOT + "/Branding"),
}
LISTS = {"livetv": {"ListingProviders": "Id", "TunerHosts": "Id"}}


def sections(api: OpenAPI, stores: dict[str, str]) -> dict[str, Section]:
    route = api.paths[ROOT + "/{key}"]
    if not route.get or not route.post:
        raise ValueError("Jellyfin no longer supports named configurations")

    fields = RequestFields(api, SECRETS)
    result = {
        name: section(read, fields.posted(write), {"method": "POST", "path": write})
        for name, (read, write) in SECTIONS.items()
    }
    for name, model in stores.items():
        if name in SECTIONS:
            continue
        path = f"{ROOT}/{name}"
        settings = fields.component(model)
        settings.pop("required", None)
        result[name] = section(
            path, settings, {"method": "POST", "path": path}, lists=LISTS.get(name)
        )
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
