"""Values derived from the translated field constraints, independent of validators."""

from collections.abc import Iterator
from typing import Any

type Field = dict[str, Any]
type Example = tuple[str, bool, object]


def scalar(field: Field) -> Iterator[Example]:
    if "enum" in field:
        yield "first choice", True, field["enum"][0]
        yield "unknown choice", False, "outside-enum"
        return

    match field.get("type"):
        case "integer" | "number":
            yield from numbers(field)
        case "boolean":
            yield "false", True, False
            yield "string boolean", False, "false"
        case "string":
            yield "wrong type", False, 1
            if field.get("pattern") == "^/":
                yield "absolute path", True, "/run/example"
                yield "relative path", False, "relative"
            elif field.get("minLength"):
                yield "nonempty", True, "sample"
                yield "empty", False, ""
            else:
                yield "empty", True, ""


def numbers(field: Field) -> Iterator[Example]:
    integer = field["type"] == "integer"
    for key, step in (("minimum", -1), ("maximum", 1)):
        if key in field:
            bound = int(field[key]) if integer else field[key]
            yield key, True, bound
            yield f"outside {key}", False, bound + step
    if not {"minimum", "maximum"} & field.keys():
        yield "zero", True, 0
    if integer:
        yield "fraction", False, 1.5
    else:
        yield "string number", False, "1"
