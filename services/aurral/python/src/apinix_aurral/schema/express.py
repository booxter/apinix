"""Express only describes the registered download controls and date format."""

from pathlib import Path

from apinix_core.model import Collection, FieldSchema, Section
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import settings_section

from .registry import Registry, read_registry
from .routes import Route, read_routes

DESCRIPTION = (
    "This release uses Express. Apinix reads the settings handler "
    "and download client registry. Other routes are not included."
)


def describe(registry: Registry, body: FieldSchema) -> None:
    """Use the published client controls for untyped Express settings."""
    fields = properties(body)
    fields["dateTimeFormat"].update({"type": "string", "enum": registry.date_formats})
    clients = {}
    for name, client in registry.clients.items():
        if name not in registry.integrations:
            raise ValueError(f"Unknown download client {name}")
        options = {}
        for item in client.fields:
            model = item.schema()
            if (
                item.secret
                or item.type == "password"
                or (name, item.key) in registry.sensitive
            ):
                model["format"] = "password"
            options[item.key] = model
        clients[name] = object_schema(options)
    fields["integrations"].update(object_schema(clients))


def routes(source: Path) -> dict[str, Route]:
    captured = read_routes(source)
    describe(read_registry(source), captured["POST /settings"]["input"]["json"])
    return captured


def configuration(
    fields: RequestFields, _source: Path
) -> tuple[dict[str, Section], dict[str, Collection]]:
    result = settings_section(fields, "/settings")
    result["partial"] = True
    options = properties(result["settings"])
    result["settings"] = object_schema(
        {key: options[key] for key in ("dateTimeFormat", "integrations")}
    )
    return {"server": result}, {}
