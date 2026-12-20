from apinix_core.model import FieldSchema, Reference

type Fields = dict[str, FieldSchema]


def object_schema(
    fields: Fields,
    *,
    required: list[str] | None = None,
    on_create: FieldSchema | None = None,
) -> FieldSchema:
    schema: FieldSchema = {
        "type": "object",
        "properties": fields,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    if on_create:
        schema["onCreate"] = on_create
    return schema


def secret(name: str, description: str | None = None) -> FieldSchema:
    return {
        "type": "string",
        "pattern": "^/",
        "secretFor": name,
        "description": description or f"Absolute path to a file containing {name}.",
    }


def add_references(
    fields: Fields,
    links: dict[str, Reference],
    *,
    nonempty: bool = False,
    unique: bool = False,
    descriptions: dict[str, str] | None = None,
) -> None:
    for path, link in links.items():
        *parents, alias = path.split(".")
        target = fields
        for parent in parents:
            target = properties(target[parent])
        name: FieldSchema = {"type": "string"}
        if nonempty:
            name["minLength"] = 1
        field: FieldSchema = {"type": "array", "items": name} if link["many"] else name
        if unique and link["many"]:
            field["uniqueItems"] = True
        if descriptions and path in descriptions:
            field["description"] = descriptions[path]
        target[alias] = field


def properties(model: object) -> Fields:
    if not isinstance(model, dict):
        raise TypeError("Expected an object schema")
    fields = model.get("properties", {})
    if not isinstance(fields, dict):
        raise TypeError("Expected object properties")
    return fields
