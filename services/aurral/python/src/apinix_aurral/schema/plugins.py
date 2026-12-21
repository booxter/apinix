from pathlib import Path

import msgspec
from openapi_pydantic.v3.v3_0 import Reference

from apinix_core.contract import Write
from apinix_core.model import Collection, FieldSchema
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields, request_model
from apinix_schema.resources import collection


class Setting(msgspec.Struct):
    key: str
    type: str
    label: str


class Plugin(msgspec.Struct):
    id: str
    settings: list[Setting] = msgspec.field(default_factory=list)

    def options(self) -> FieldSchema:
        fields: dict[str, FieldSchema] = {}
        for item in self.settings:
            if item.type == "password":
                fields[item.key] = {"type": "string", "format": "password"}
            else:
                fields[item.key] = {
                    "type": {
                        "text": "string",
                        "boolean": "boolean",
                        "number": "number",
                    }[item.type],
                    "description": item.label,
                }
        return {
            "type": "object",
            "properties": fields,
            "x-apinix-source": "models/plugins.json",
        }


def plugin_schemas(source: Path) -> dict[str, FieldSchema]:
    manifests = msgspec.json.decode(
        (source / "models/plugins.json").read_bytes(), type=list[Plugin]
    )
    return {item.id: item.options() for item in manifests}


def plugins(fields: RequestFields, write: Write) -> Collection:
    entries = {}
    for path, route in fields.api.paths.items():
        parent, _, name = path.rpartition("/")
        if parent != "/plugins" or not route.put or "{" in name:
            continue
        model = request_model(fields.api, route.put)
        settings = (model.properties or {}).get("settings")
        if (
            isinstance(settings, Reference)
            and settings.ref == f"#/components/schemas/Plugin.{name}"
        ):
            options = properties(fields.field(model))
            options["settings"] = object_schema(properties(options["settings"]))
            entries[name] = object_schema(options)
    return collection(
        "/plugins",
        "id",
        object_schema(entries),
        envelope="plugins",
        keyed=True,
        partial=True,
        kind="plugins",
        write=write,
    )
