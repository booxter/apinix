"""Translate Seerr's discovered API into settings and collections."""

from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Write
from apinix_core.model import Collection, Section
from apinix_schema.documents import versioned
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection, identify, settings_section
from apinix_schema.validation import validate

from .coverage import check_routes
from .openapi import discover
from .policies import blocklist, rules, sliders
from .users import users

# Seerr's settings types do not mark credentials as passwords.
AGENTS = {
    "Discord": ("webhookUrl",),
    "Email": ("authPass", "pgpPrivateKey", "pgpPassword"),
    "Gotify": ("token",),
    "Ntfy": ("password", "token"),
    "Pushbullet": ("accessToken",),
    "Pushover": ("accessToken", "userToken"),
    "Slack": ("webhookUrl",),
    "Telegram": ("botAPI", "chatId"),
    "Webhook": ("webhookUrl", "authHeader", "customHeaders.value", "jsonPayload"),
    "Webpush": (),
}
SECRETS = frozenset(
    {
        ("DiscoveredProxySettings", "password"),
        *(
            (f"Discovered{name}Settings", "apiKey")
            for name in ("Jellyfin", "Tautulli", "Radarr", "Sonarr")
        ),
        *(
            (f"DiscoveredNotificationAgent{name}", f"options.{field}")
            for name, fields in AGENTS.items()
            for field in fields
        ),
    }
)


def settings(fields: RequestFields) -> dict[str, Section]:
    # Setup selects the server type. Jellyfin's server ID is read-only
    # under a different spelling in the request schema (serverID).
    excluded = {"Main": ("mediaServerType",), "Jellyfin": ("serverId",)}
    sections: dict[str, Section] = {}
    for name in ("Main", "Network", "Jellyfin", "Plex", "Tautulli"):
        path = f"/settings/{name.lower()}"
        sections[name.lower()] = settings_section(
            fields,
            path,
            write=fields.replacement(Write(method="POST", path=path)),
            component=f"Discovered{name}Settings",
            exclude=excluded.get(name, ()),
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
    for name in AGENTS:
        component = "Config" if name == "Webpush" else name
        sections[f"notifications{name}"] = settings_section(
            fields,
            f"/settings/notifications/{name.lower()}",
            component=f"DiscoveredNotificationAgent{component}",
        )
    return sections


def connection(fields: RequestFields, name: str) -> Collection:
    key = name.lower()
    path = f"/settings/{key}"
    model = fields.component(f"Discovered{name}Settings")
    options = properties(model)
    options.pop("name")
    options.pop("id")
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


def resources(fields: RequestFields) -> tuple[dict[str, Collection], set[str]]:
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

    bulk = set()
    for server in ("plex", "jellyfin"):
        path = f"/settings/{server}/library"
        write = Write(
            method="PUT", path=path + "/{libraryId}", project={"enabled": "enabled"}
        )
        # Earlier GET endpoints replace the entire enabled set, including
        # libraries the user never declared. Only offer individual writes.
        if not fields.supports(path, write):
            bulk.add(f"GET {path}")
            continue
        result[f"{server}Libraries"] = collection(
            path, "id", fields.request(write), write=write
        )
    return result, bulk


def extract(api: OpenAPI, release: str) -> dict[str, object]:
    fields = RequestFields(api, SECRETS)
    sections = settings(fields)
    collections, bulk = resources(fields)
    identify(api, sections, collections)
    validate(api, sections, collections)
    check_routes(api, sections, collections, bulk)
    return {"version": release, "sections": sections, "resources": collections}


def translate(source: Path) -> Iterator[tuple[str, dict[str, object]]]:
    for _, directory, api in versioned(source, discover):
        yield f"{directory.name}.json", extract(api, source.name)
