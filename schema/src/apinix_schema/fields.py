from .model import FieldSchema, Reference

type Fields = dict[str, FieldSchema]


def object_schema(fields: Fields) -> FieldSchema:
    return {"type": "object", "properties": fields, "additionalProperties": False}


def secret(name: str, description: str | None = None) -> FieldSchema:
    return {
        "type": "string",
        "pattern": "^/",
        "secretFor": name,
        "description": description or f"Absolute path to a file containing {name}.",
    }


def reference_field(
    link: Reference, *, nonempty: bool = False, unique: bool = False
) -> FieldSchema:
    name: FieldSchema = {"type": "string"}
    if nonempty:
        name["minLength"] = 1
    field: FieldSchema = {"type": "array", "items": name} if link["many"] else name
    if unique and link["many"]:
        field["uniqueItems"] = True
    return field


def properties(model: object) -> Fields:
    if not isinstance(model, dict):
        raise TypeError("Expected an object schema")
    fields = model.get("properties", {})
    if not isinstance(fields, dict):
        raise TypeError("Expected object properties")
    return fields
