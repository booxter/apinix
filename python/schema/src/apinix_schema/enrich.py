"""Work on wire schemas before projecting them into Nix options."""

from collections.abc import Mapping

from .components import Schema, mapping
from .fields import properties


def child(root: Mapping[str, object], *keys: str) -> Schema:
    model = mapping(root)
    for key in keys:
        model = mapping(model[key])
    return model


def request(paths: Mapping[str, object], path: str, method: str = "post") -> Schema:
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
        field["x-apinix-sensitive"] = True
    else:
        field["format"] = "password"
