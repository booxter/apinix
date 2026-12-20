from openapi_pydantic.v3.v3_0 import OpenAPI, Reference, Schema

from ..openapi import normalize, resolve


def item_schema(api: OpenAPI, model: Schema, key: str) -> Schema:
    array = resolve(api, (model.properties or {})[key])
    if not isinstance(array.items, (Schema, Reference)):
        raise TypeError(f"{key}: expected an array")
    return resolve(api, array.items)


def format_specifications(api: OpenAPI, model: Schema) -> dict[str, object]:
    specification = item_schema(api, model, "specifications")
    fields = {
        name: normalize(resolve(api, field))
        for name, field in (specification.properties or {}).items()
        if name in {"implementation", "negate", "required"}
    }
    fields["fields"] = {"type": "object", "additionalProperties": True}
    return {
        "type": "object",
        "additionalProperties": {
            "type": "object",
            "properties": fields,
            "additionalProperties": False,
        },
    }


def scores(api: OpenAPI, model: Schema) -> dict[str, object]:
    item = item_schema(api, model, "formatItems")
    score = resolve(api, (item.properties or {})["score"])
    return {"type": "object", "additionalProperties": normalize(score)}
