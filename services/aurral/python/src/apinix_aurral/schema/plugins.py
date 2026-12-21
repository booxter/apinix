from pathlib import Path

import msgspec
from openapi_pydantic.v3.v3_0 import Reference

from apinix_core.contract import Write
from apinix_core.model import Collection, FieldSchema
from apinix_schema.components import mapping
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields, write_operation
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
            "x-apinix-plugin-id": self.id,
            "x-apinix-source": "models/plugins.json",
        }


def plugin_schemas(source: Path) -> dict[str, FieldSchema]:
    manifests = msgspec.json.decode(
        (source / "models/plugins.json").read_bytes(), type=list[Plugin]
    )
    return {f"Plugin.{item.id}": item.options() for item in manifests}


def plugins(fields: RequestFields, write: Write) -> Collection:
    common = properties(fields.request(write))
    common.pop("settings")
    operation = write_operation(fields.api.paths[write["path"]], write)
    variants = mapping((operation.model_extra or {}).get("x-apinix-plugin-settings"))
    entries = {}
    for name, ref in variants.items():
        model = fields.field(Reference.model_validate(ref))
        settings = object_schema(properties(model))
        entries[name] = object_schema(common | {"settings": settings})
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
