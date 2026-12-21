"""Work on wire schemas before projecting them into Nix options."""

from .components import Schema, mapping
from .fields import properties


def child(model: Schema, *keys: str) -> Schema:
    for key in keys:
        model = mapping(model[key])
    return model


def request(paths: Schema, path: str, method: str = "post") -> Schema:
    return child(
        paths, path, method, "requestBody", "content", "application/json", "schema"
    )


def credential(model: Schema, path: str) -> None:
    """Mark the wire property, including inside arrays of records."""
    name, _, rest = path.partition(".")
    field = properties(model)[name]
    if rest:
        credential(mapping(field.get("items", field)), rest)
    elif field.get("type") == "array":
        field["x-sensitive"] = True
    else:
        field["format"] = "password"
