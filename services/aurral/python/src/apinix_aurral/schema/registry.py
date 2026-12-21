from copy import deepcopy
from pathlib import Path

import msgspec

from apinix_core.model import FieldSchema
from apinix_schema.enrich import child, credential, request
from apinix_schema.fields import properties
from apinix_schema.validation import check_coverage


class ClientField(msgspec.Struct):
    key: str
    label: str
    type: str
    options: list[dict[str, str]] | None = None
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
    date_formats: list[str]
    clients: dict[str, Client]
    sensitive: list[tuple[str, str]]
    integrations: list[str]
    tiers: list[dict[str, object]]


def read_registry(source: Path) -> Registry:
    return msgspec.json.decode(
        (source / "models/registry.json").read_bytes(), type=Registry
    )


def integrations(model: FieldSchema, registry: Registry) -> None:
    groups = properties(model)
    credential(model, "general.apiKey")
    # readAppSettings explicitly removes this legacy object.
    groups.pop("musicbrainz", None)
    check_coverage(
        "Aurral integrations",
        set(groups),
        set(registry.integrations),
        {"webhooks", "plex"},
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
        if name in groups and key in properties(groups[name]):
            credential(model, f"{name}.{key}")
    # These credentials are outside the encrypted storage registry.
    for path in (
        "ticketmaster.apiKey",
        "webhooks.url",
        "webhooks.headers.value",
        "webhooks.body",
    ):
        credential(model, path)


def enrich(paths: dict[str, FieldSchema], source: Path) -> None:
    registry = read_registry(source)
    readable = child(
        paths["/settings"],
        "get",
        "responses",
        "200",
        "content",
        "application/json",
        "schema",
    )
    body = request(paths, "/settings")
    options = properties(body)
    for key in (
        "qualityProfile",
        "security",
        "inbox",
        "pathMappings",
        "dateTimeFormat",
        "integrations",
    ):
        if options[key] not in ({}, {"type": "object", "additionalProperties": {}}):
            raise ValueError(f"{key} already has a request model")
        options[key] = deepcopy(properties(readable)[key])
        options[key].pop("required", None)
    origin = child(paths["/settings"], "post", "x-apinix-source")
    origin["settings"] = ["GET /settings", "models/registry.json"]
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

    permissions = properties(options["security"])["defaultPermissions"]
    create = request(paths, "/users")
    # The route checks both fields after Valibot accepts the body.
    create["required"] = ["username", "password"]
    update = request(paths, "/users/{id}", "patch")
    for model in (create, update):
        properties(model)["permissions"] = permissions
        credential(model, "password")
    credential(update, "currentPassword")
