"""Translate Seerr's discovered API into settings and collections."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Write
from apinix_core.model import Collection, Section
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection, identify, settings_section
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
    model = fields.posted(path)
    options = properties(model)
    options.pop("name")
    insert = Write(method="POST", path=path)
    required = set(fields.request_model(insert).required or []) - {"name"}
    # Creation requirements come from the validator. A later update can
    # inherit any of them from the existing server connection.
    create = [
        key for key, field in options.items() if field.get("secretFor", key) in required
    ]
    if len(create) != len(required):
        raise ValueError(f"{path}: missing required creation fields")
    return collection(
        path,
        "name",
        object_schema(options, on_create={"required": create}),
        identifier="id",
        insert=insert,
        write=fields.replacement(Write(method="PUT", path=f"{path}/{{{key}Id}}")),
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
        result[f"{server}Libraries"] = collection(
            path, "id", fields.request(write), write=write
        )
    return result


def extract(api: OpenAPI, release: str, _version: int = 1) -> dict[str, object]:
    fields = RequestFields(api)
    sections = settings(fields)
    collections = resources(fields)
    identify(api, sections, collections)
    validate(api, sections, collections)
    check_routes(api, sections, collections)
    return {"version": release, "sections": sections, "resources": collections}
