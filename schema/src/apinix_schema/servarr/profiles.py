from openapi_pydantic.v3.v3_0 import OpenAPI, Schema

from ..openapi import normalize, resolve
from .formats import item_schema


def profile_fields(
    api: OpenAPI, model: Schema, fields: dict[str, dict[str, object]]
) -> None:
    # The live template owns IDs and recursive groups. Select its choices by name.
    for key in ("items", "primaryAlbumTypes", "secondaryAlbumTypes", "releaseStatuses"):
        if key not in fields:
            continue
        item = item_schema(api, model, key)
        properties: dict[str, object] = {"name": {"type": "string", "minLength": 1}}
        for name, definition in (item.properties or {}).items():
            if name not in {
                "id",
                "name",
                "items",
                "quality",
                "albumType",
                "releaseStatus",
            }:
                properties[name] = normalize(resolve(api, definition))
        fields[key]["items"] = {
            "type": "object",
            "properties": properties,
            "required": ["name", "allowed"],
            "additionalProperties": False,
        }

    if "cutoff" in fields:
        fields["cutoff"] = {"type": "string", "minLength": 1}
