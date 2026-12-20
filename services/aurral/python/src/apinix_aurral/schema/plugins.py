from pathlib import Path

import msgspec

from apinix_core.contract import Write
from apinix_core.model import Collection, FieldSchema
from apinix_schema.fields import object_schema, properties, secret
from apinix_schema.openapi import RequestFields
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
                fields[item.key + "File"] = secret(item.key)
            else:
                fields[item.key] = {
                    "type": {
                        "text": "string",
                        "boolean": "boolean",
                        "number": "number",
                    }[item.type],
                    "description": item.label,
                }
        return object_schema(fields)


def plugins(fields: RequestFields, source: Path) -> Collection:
    manifests = msgspec.json.decode(
        (source / "models/plugins.json").read_bytes(), type=list[Plugin]
    )
    write = Write(method="PUT", path="/plugins/{id}")
    common = properties(fields.request(write))
    common.pop("settings")
    entries = {
        item.id: object_schema(common | {"settings": item.options()})
        for item in manifests
    }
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
