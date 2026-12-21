"""Describe the value of each field by implementation and field name."""

import json
from pathlib import Path

from pydantic import TypeAdapter

from apinix_schema.components import Schema, mapping
from apinix_schema.documents import original
from apinix_schema.enrich import child
from apinix_servarr.shared import VARIANTS

from .collections import COLLECTIONS
from .implementations import field_schemas


def annotate(api: Schema, templates: Schema) -> None:
    for path, data in templates.items():
        operation = child(api, "paths", path, "get")
        policy = COLLECTIONS[path.split("/")[-2]]
        if policy.defaults_only:
            continue
        operation["x-apinix-source"] = path
        if policy.kind in VARIANTS:
            # The wire format is a list of name/value pairs. Its value schema
            # depends on both the enclosing implementation and the field name.
            operation["x-apinix-field-schemas"] = field_schemas(data)
        elif policy.kind in {"profile", "delay"}:
            media = child(operation, "responses", "200", "content", "application/json")
            if "example" in media or "examples" in media:
                raise ValueError(f"Conflicting template example: {path}")
            media["example"] = data
        else:
            raise ValueError(f"Unclassified template: {path}")


def discover(source: Path) -> Schema:
    api = original(source)
    # StaticResource's catch-all parameter cannot be bound on the literal root.
    root = child(api, "paths", "/", "get")
    if root.get("tags") == ["StaticResource"] and "parameters" in root:
        root["parameters"] = [
            parameter
            for parameter in TypeAdapter(list[Schema]).validate_python(
                root["parameters"]
            )
            if (parameter.get("in"), parameter.get("name")) != ("path", "path")
        ]
    annotate(api, mapping(json.loads((source / "templates.json").read_bytes())))
    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    info["description"] = (
        "GET schema operations include field value schemas by implementation "
        "and name in x-apinix-field-schemas, profile choices and delay protocols. "
        "Selector cardinality may be unknown.\n\n" + str(info.get("description", ""))
    )
    return api
