from openapi_pydantic.v3.v3_0 import OpenAPI, Schema
from pydantic import BaseModel, Field, TypeAdapter

from ..openapi import normalize, resolve
from .specifications import item_schema

CHOICE_FIELDS = ("items", "primaryAlbumTypes", "secondaryAlbumTypes", "releaseStatuses")


class NamedChoice(BaseModel):
    name: str


class ProfileItem(BaseModel):
    name: str | None = None
    quality: NamedChoice | None = None
    album_type: NamedChoice | None = Field(None, alias="albumType")
    release_status: NamedChoice | None = Field(None, alias="releaseStatus")

    def label(self) -> str:
        # The group itself is selectable, not its individual members.
        choice = self.quality or self.album_type or self.release_status
        if choice:
            return choice.name
        if not self.name:
            raise ValueError("Unnamed profile choice")
        return self.name


class DelayProtocol(NamedChoice):
    protocol: str


class DelayTemplate(BaseModel):
    items: list[DelayProtocol] = Field(min_length=1)


def protocols(data: object) -> list[dict[str, str]]:
    template = DelayTemplate.model_validate(data, strict=True)
    return [item.model_dump() for item in template.items]


def profile_choices(data: object) -> dict[str, list[str]]:
    if not isinstance(data, dict):
        raise TypeError("Expected a profile template")
    items = TypeAdapter(list[ProfileItem])
    result = {}
    for field in CHOICE_FIELDS:
        if field in data:
            choices = items.validate_python(data[field], strict=True)
            result[field] = [item.label() for item in choices]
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


def scores(api: OpenAPI, model: Schema) -> dict[str, object]:
    item = item_schema(api, model, "formatItems")
    score = resolve(api, (item.properties or {})["score"])
    return {"type": "object", "additionalProperties": normalize(score)}
