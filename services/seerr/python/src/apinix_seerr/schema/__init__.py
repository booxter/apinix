"""Translate Seerr's discovered API into settings and collections."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Write
from apinix_core.model import Collection, Section
from apinix_schema.enrich import child
from apinix_schema.fields import properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import (
    collection,
    identify,
    paired_settings,
    settings_section,
)
from apinix_schema.validation import validate

from .coverage import check_routes
from .openapi import discover as discover
from .policies import blocklist, rules, sliders
from .users import users


def settings(fields: RequestFields) -> dict[str, Section]:
    sections: dict[str, Section] = {}
    for name in ("Main", "Network", "Jellyfin", "Plex", "Tautulli"):
        path = f"/settings/{name.lower()}"
        sections[name.lower()] = settings_section(
            fields,
            path,
            write=fields.replacement(Write(method="POST", path=path)),
            exclude=("mediaServerType",) if name == "Main" else (),
        )
    # Plex requires a complete connection. Notification agents replace the
    # whole object. The other handlers merge supplied properties.
    for key in ("main", "network", "jellyfin", "tautulli"):
        sections[key]["partial"] = True
    # Seerr installs its network middleware at startup.
    sections["network"]["restart"] = True
    path = "/settings/metadatas"
    sections["metadata"] = settings_section(
        fields, path, write=Write(method="PUT", path=path)
    )
    prefix = "/settings/notifications/"
    for route, item in fields.api.paths.items():
        if route.startswith(prefix) and item.post and item.get:
            name = route.removeprefix(prefix).capitalize()
            sections[f"notifications{name}"] = settings_section(fields, route)
    return sections


def connection(fields: RequestFields, name: str) -> Collection:
    key = name.lower()
    path = f"/settings/{key}"
    insert = Write(method="POST", path=path)
    write = fields.replacement(Write(method="PUT", path=f"{path}/{{{key}Id}}"))
    model = paired_settings(fields, insert, write, identity="name")
    required = child(model, "onCreate")["required"]
    if not isinstance(required, list):
        raise TypeError("Invalid connection creation requirements")
    required.remove("activeProfileId")
    options = properties(model)
    for field in ("tags", "animeTags"):
        if field in options:
            options[field].update(
                dynamicChoices={"source": "tags"},
                description=f"Tag labels or IDs on the connected {name} server.",
            )

    for profile in ("activeProfile", "activeAnimeProfile"):
        if f"{profile}Name" not in options:
            continue
        options[f"{profile}Name"].update(
            minLength=1,
            dynamicChoices={"source": "qualityProfiles", "field": f"{profile}Id"},
            description=f"Exact quality profile name on the connected {name} server.",
        )
    return collection(
        path,
        "name",
        model,
        kind="connection",
        identifier="id",
        insert=insert,
        write=write,
    )


def resources(fields: RequestFields) -> dict[str, Collection]:
    result: dict[str, Collection] = {
        name.lower(): connection(fields, name) for name in ("Radarr", "Sonarr")
    }
    result["users"] = users(fields)
    result["discoverSliders"] = sliders(fields)
    result["overrideRules"] = rules(fields)
    result["blocklist"] = blocklist(fields)
    schedule = Write(
        method="POST",
        path="/settings/jobs/{jobId}/schedule",
        project={"schedule": "cronSchedule"},
    )
    job = fields.request(schedule)
    properties(job)["schedule"]["wire"] = "cronSchedule"
    result["jobs"] = collection("/settings/jobs", "id", job, write=schedule)

    for server in ("plex", "jellyfin"):
        path = f"/settings/{server}/library"
        write = Write(
            method="PUT", path=path + "/{libraryId}", project={"enabled": "enabled"}
        )
        library = fields.request(write)
        properties(library)["name"] = {
            "type": "string",
            "minLength": 1,
            "description": (
                "Select a unique library by name on this server. "
                "If omitted, the entry key is the library ID."
            ),
        }
        result[f"{server}Libraries"] = collection(
            path, "id", library, kind="library", write=write
        )
    return result


def extract(api: OpenAPI, release: str, _version: int = 1) -> dict[str, object]:
    fields = RequestFields(api)
    sections = settings(fields)
    collections = resources(fields)
    identify(api, sections, collections)
    validate(
        api,
        sections,
        collections,
        handler_kinds=frozenset({"connection", "library", "overrideRule"}),
    )
    check_routes(api, sections, collections)
    return {"version": release, "sections": sections, "resources": collections}
