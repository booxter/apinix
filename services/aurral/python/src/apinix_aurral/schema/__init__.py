"""Generate Aurral settings from captured routes."""

from collections.abc import Iterator
from pathlib import Path

import msgspec
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Write
from apinix_core.model import Collection, FieldSchema, Section
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields, protect
from apinix_schema.resources import (
    collection,
    identify,
    read_model,
    section,
    settings_section,
    supplement,
)
from apinix_schema.validation import check_coverage, validate

from .coverage import check_routes
from .openapi import discover
from .plugins import plugins


class ClientField(msgspec.Struct):
    key: str
    label: str
    type: str
    secret: bool = False
    min: int | None = None
    max: int | None = None

    def annotate(self, field: FieldSchema) -> None:
        field["description"] = self.label
        if self.min is not None:
            field["minimum"] = self.min
        if self.max is not None:
            field["maximum"] = self.max


class Client(msgspec.Struct):
    fields: list[ClientField]


class Registry(msgspec.Struct, rename="camel"):
    tiers: list[dict[str, object]]
    date_formats: list[str]
    clients: dict[str, Client]
    sensitive: list[tuple[str, str]]
    integrations: list[str]


def integrations(model: FieldSchema, registry: Registry) -> None:
    groups = properties(model)
    # The general group contains the server's own API key. Rotating it
    # requires a separate credential handoff.
    groups.pop("general")
    # readAppSettings explicitly removes this legacy object.
    groups.pop("musicbrainz")
    check_coverage(
        "Aurral integrations", set(groups), set(registry.integrations), {"webhooks"}
    )
    check_coverage(
        "Aurral integration models",
        set(registry.integrations),
        set(groups),
        {"general"},
    )
    for group in groups.values():
        group.pop("required", None)

    sensitive = set(registry.sensitive)
    for name, client in registry.clients.items():
        for item in client.fields:
            item.annotate(properties(groups[name])[item.key])
            if item.secret or item.type == "password":
                sensitive.add((name, item.key))

    for name, key in sorted(sensitive):
        if name in groups:
            protect(model, f"{name}.{key}")
    # These credentials are outside the encrypted storage registry.
    for path in (
        "ticketmaster.apiKey",
        "webhooks.url",
        "webhooks.headers.value",
        "webhooks.body",
    ):
        protect(model, path)


def server(fields: RequestFields, registry: Registry) -> Section:
    result = settings_section(fields, "/settings")
    supplement(
        fields,
        result,
        "qualityProfile",
        "security",
        "inbox",
        "pathMappings",
        "dateTimeFormat",
        "integrations",
    )
    result["partial"] = True
    # The handler defaults omitted inbox flags and replaces permission maps.
    result["replaceFields"] = [
        "inbox",
        "security.defaultPermissions",
        "integrations.prowlarr.indexers",
        "integrations.news.groups",
    ]
    options = properties(result["settings"])
    integrations(options["integrations"], registry)
    options["dateTimeFormat"]["enum"] = registry.date_formats
    profile = properties(options["qualityProfile"])
    tier: FieldSchema = {
        "type": "string",
        "enum": [item["id"] for item in registry.tiers],
    }
    profile["cutoff"] = tier
    for name in ("enabled", "order"):
        profile[name]["items"] = tier
    return result


def worker_settings(fields: RequestFields) -> Section:
    # The request accepts strings as well as numbers for concurrency.
    # Use the representation returned by the server for stable comparisons.
    path = "/playlists/worker/settings"
    write = Write(method="PUT", path=path)
    readable = properties(fields.field(read_model(fields.api, path)))
    keys = fields.request_model(write).properties or {}
    model = object_schema({key: readable[key] for key in keys})
    return section(path, model, write)


def users(fields: RequestFields, server_settings: Section) -> Collection:
    update = Write(method="PATCH", path="/users/{id}")
    model = fields.request(update)
    options = properties(model)
    options.pop("currentPassword")
    options.pop("password")
    # Aurral uses the same permission map for account defaults and users.
    security = properties(server_settings["settings"])["security"]
    options["permissions"] = properties(security)["defaultPermissions"]
    initial = properties(fields.posted("/users"))
    options["password"] = initial["password"]
    protect(model, "password")
    options["passwordFile"]["createOnly"] = True
    model["onCreate"] = {"required": ["passwordFile"]}
    return collection(
        "/users",
        "username",
        model,
        identifier="id",
        partial=True,
        insert=Write(method="POST", path="/users", omit=["status"]),
        write=update,
    )


def translate(source: Path) -> Iterator[tuple[str, dict[str, object]]]:
    api = OpenAPI.model_validate(discover(source, source.name))
    fields = RequestFields(api)
    registry = msgspec.json.decode(
        (source / "models/registry.json").read_bytes(), type=Registry
    )
    sections = {
        "server": server(fields, registry),
        "playlistWorker": worker_settings(fields),
    }
    sections["playlistWorker"]["partial"] = True
    resources = {
        "plugins": plugins(fields, source),
        "users": users(fields, sections["server"]),
        "libraryFolders": collection(
            "/library/files/read-only-folders",
            "path",
            object_schema({}),
            envelope="folders",
            identityOnly=True,
            insert=Write(method="POST", path="/library/files/read-only-folders"),
        ),
    }
    identify(api, sections, resources)
    validate(api, sections, resources, adapters=frozenset({"plugins"}))
    check_routes(api, sections, resources)
    yield (
        "schema.json",
        {"version": source.name, "sections": sections, "resources": resources},
    )
