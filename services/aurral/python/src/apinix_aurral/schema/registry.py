from pathlib import Path

import msgspec

from apinix_core.model import FieldSchema
from apinix_schema.fields import object_schema, properties


class ClientField(msgspec.Struct):
    key: str
    label: str
    type: str
    options: list[dict[str, str]] | None = None
    secret: bool = False
    min: int | None = None
    max: int | None = None

    def schema(self) -> FieldSchema:
        model: FieldSchema = {
            "type": {
                "text": "string",
                "url": "string",
                "path": "string",
                "password": "string",
                "select": "string",
                "number": "number",
                "toggle": "boolean",
            }[self.type]
        }
        if self.options:
            model["enum"] = [choice["value"] for choice in self.options]
        self.annotate(model)
        return model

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
    tiers: list[dict[str, object]] | None = None

    def describe(self, body: FieldSchema) -> None:
        """Use the published client controls for untyped Express settings."""
        fields = properties(body)
        fields["dateTimeFormat"].update({"type": "string", "enum": self.date_formats})
        clients = {}
        for name, client in self.clients.items():
            if name not in self.integrations:
                raise ValueError(f"Unknown download client {name}")
            options = {}
            for item in client.fields:
                model = item.schema()
                if (
                    item.secret
                    or item.type == "password"
                    or (name, item.key) in self.sensitive
                ):
                    model["format"] = "password"
                options[item.key] = model
            clients[name] = object_schema(options)
        fields["integrations"].update(object_schema(clients))


def read_registry(source: Path) -> Registry:
    return msgspec.json.decode(
        (source / "models/registry.json").read_bytes(), type=Registry
    )
