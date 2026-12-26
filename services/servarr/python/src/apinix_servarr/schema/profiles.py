from openapi_pydantic.v3.v3_0 import OpenAPI, Schema
from pydantic import BaseModel, Field, TypeAdapter

from apinix_schema.openapi import (
    normalize,
    resolve,
    response_media,
    writable_properties,
)
from apinix_servarr.shared import CHOICE_FIELDS, CHOICE_KEYS, choice_name

from .specifications import item_schema


class Language(BaseModel):
    id: int
    name: str


def profile_languages(api: OpenAPI, version: int) -> dict[str, int]:
    operation = api.paths[f"/api/v{version}/language"].get
    if not operation:
        raise ValueError("Missing language list")
    languages = TypeAdapter(list[Language]).validate_python(
        response_media(operation).example, strict=True
    )
    ids = {item.name: item.id for item in languages}
    if not ids or len(ids) != len(languages) or len(set(ids.values())) != len(ids):
        raise ValueError("Missing or ambiguous profile languages")
    return ids


class DelayProtocol(BaseModel):
    name: str
    protocol: str


class DelayTemplate(BaseModel):
    items: list[DelayProtocol] = Field(min_length=1)


def protocols(data: object) -> list[dict[str, str]]:
    template = DelayTemplate.model_validate(data, strict=True)
    return [item.model_dump() for item in template.items]


def profile_choices(data: object) -> dict[str, list[str]]:
    if not isinstance(data, dict):
        raise TypeError("Expected a profile template")
    items = TypeAdapter(list[dict[str, object]])
    result = {}
    for field in CHOICE_FIELDS:
        if field in data:
            choices = items.validate_python(data[field], strict=True)
            result[field] = [choice_name(item) for item in choices]
    if not result:
        raise ValueError("No profile choices found")
    return result


def profile_fields(
    api: OpenAPI, model: Schema, fields: dict[str, dict[str, object]]
) -> None:
    # The live template owns IDs and recursive groups. Select its choices by name.
    for key in CHOICE_FIELDS:
        if key not in fields:
            continue
        item = item_schema(api, model, key)
        properties: dict[str, object] = {"name": {"type": "string", "minLength": 1}}
        for name, definition in writable_properties(api, item):
            if name not in {
                "id",
                "name",
                "items",
                *CHOICE_KEYS,
            }:
                properties[name] = normalize(resolve(api, definition))
        fields[key]["items"] = {
            "type": "object",
            "properties": properties,
            "required": ["name"],
            "additionalProperties": False,
        }

    if "cutoff" in fields:
        fields["cutoff"] = {"type": "string", "minLength": 1}


def scores(api: OpenAPI, model: Schema) -> dict[str, object]:
    item = item_schema(api, model, "formatItems")
    score = resolve(api, (item.properties or {})["score"])
    return {"type": "object", "additionalProperties": normalize(score)}
