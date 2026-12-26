from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Section
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import identify, settings_section
from apinix_schema.validation import validate

from .openapi import ROOT
from .openapi import discover as discover
from .resources import resources

# Branding uses a dedicated request model to protect the splash screen path.
SECTIONS = {
    "system": (ROOT, ROOT),
    "branding": ("/Branding/Configuration", ROOT + "/Branding"),
}
LISTS = {"livetv": {"ListingProviders": "Id", "TunerHosts": "Id"}}


def sections(api: OpenAPI) -> dict[str, Section]:
    route = api.paths[ROOT + "/{key}"]
    if not route.get or not route.post:
        raise ValueError("Jellyfin no longer supports named configurations")

    fields = RequestFields(api)
    result = {
        name: settings_section(fields, read, write={"method": "POST", "path": write})
        for name, (read, write) in SECTIONS.items()
    }
    for path, item in api.paths.items():
        if (
            not path.startswith(ROOT + "/")
            or not item.get
            or not item.post
            or "{" in path
        ):
            continue
        name = path.removeprefix(ROOT + "/")
        result[name] = settings_section(fields, path)
        if name in LISTS:
            result[name]["lists"] = LISTS[name]
    return result


def extract(api: OpenAPI, release: str) -> dict[str, object]:
    settings = sections(api)
    collections = resources(RequestFields(api))
    identify(api, settings, collections)
    validate(
        api,
        settings,
        collections,
        handler_kinds=frozenset({"scheduledTasks"}),
        custom_writes=frozenset({"plugins"}),
    )
    return {"version": release, "sections": settings, "resources": collections}
