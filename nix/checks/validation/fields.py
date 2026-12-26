"""Values derived from the translated field constraints, independent of validators."""

from collections.abc import Iterator
from typing import Any

type Field = dict[str, Any]
type Example = tuple[str, bool, object]


def identifiers(field: Field) -> Iterator[Example]:
    yield "identifier", True, next(iter(field["namedIds"].values()))
    yield "unknown name", False, "outside-enum"
    yield "multiple choices", False, list(field["namedIds"])
    if field.get("allowOtherIds"):
        yield from numbers(field)
    else:
        yield "unknown ID", False, -999


def scalar(field: Field) -> Iterator[Example]:
    if "namedIds" in field:
        yield from identifiers(field)
        return
    if "reference" in field:
        yield "reference ID", True, 1
        yield "reference name", True, "sample"
        yield "empty reference", False, ""
        yield "boolean reference", False, True
        yield from numbers(field)
        return
    if "selectOptions" in field:
        value = field["selectOptions"][0]["value"]
        yield "choice", True, value
        yield "choices", True, [value]
        yield (
            "unknown choice ID",
            False,
            max(item["value"] for item in field["selectOptions"]) + 1,
        )
        yield "unknown choice", False, "outside-enum"
        yield "unknown list choice", False, ["outside-enum"]
        return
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
    if "namedFlags" in field:
        name = next(iter(field["namedFlags"]))
        yield "single string", False, name
        yield "unknown flag", False, ["outside-enum"]
        yield "duplicate flag", False, [name, name]
        yield "numeric list item", False, [field["namedFlags"][name]]

    integer = field["type"] == "integer"
    if field.get("format") == "int32":
        field = {"minimum": -2147483648, "maximum": 2147483647, **field}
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


def sample(field: Field) -> object:
    """Populate the full record once. Individual probes use smaller parents."""
    if "namedIds" in field and field["type"] == "object":
        name, identifier = next(iter(field["namedIds"].items()))
        return {"id": identifier, "name": name}
    if field.get("type") == "array":
        return [sample(field["items"])]
    if field.get("type") == "object":
        if "properties" in field:
            result = {k: sample(v) for k, v in field["properties"].items()}
            if "properties" in field.get("if", {}):
                for key, rule in field["if"]["properties"].items():
                    result[key] = rule["const"]
                for branch in field["then"]["oneOf"][1:]:
                    for key in branch["required"]:
                        del result[key]
            return result
        extra = field.get("additionalProperties")
        return {"sample": sample(extra)} if isinstance(extra, dict) else {}
    return next((value for _, valid, value in scalar(field) if valid), "sample")


def arrays(field: Field) -> Iterator[Example]:
    if "dynamicChoices" in field:
        yield "single name", True, "sample"
        yield "single ID", True, 3
        yield "names and IDs", True, ["sample", 3]
        yield "empty selection", True, []
        yield "empty name", False, ""
        yield "empty list name", False, [""]
        yield "fractional ID", False, [1.5]
        yield "boolean ID", False, True
        return
    item = field["items"]
    yield "wrong array type", False, {}
    yield "empty list", not field.get("minItems"), []
    if field.get("uniqueItems"):
        yield "duplicate item", False, [sample(item)] * 2
    for rule, valid, value in examples(item):
        yield f"item.{rule}", valid, [value]


def conditional(field: Field) -> Iterator[Example]:
    """Probe the selector and required alternatives supported by the model."""
    properties = field["properties"]
    base = {k: sample(properties[k]) for k in field["required"]}
    selectors = field["if"]["properties"]
    selected = base | {k: v["const"] for k, v in selectors.items()}
    positive = field["then"]
    yield "no alternative", False, selected
    combined = selected.copy()
    for branch in positive["oneOf"]:
        keys = branch["required"]
        choice = {k: sample(properties[k]) for k in keys}
        combined.update(choice)
        yield f"choose {keys}", True, selected | choice
        for key in keys:
            rule = properties[key] | positive.get("properties", {}).get(key, {})
            for label, valid, value in examples(rule):
                yield f"{key}.{label}", valid, selected | choice | {key: value}
    yield "conflicting alternatives", False, combined

    for key, selector in selectors.items():
        other = next(v for v in properties[key]["enum"] if v != selector["const"])
        alternate = selected | {key: other}
        yield f"alternate {key}", True, alternate
        forbidden = field["else"]["not"]["required"]
        yield (
            f"forbidden with {key}",
            False,
            alternate | {k: sample(properties[k]) for k in forbidden},
        )


def conditional_lists(field: Field, required: Field) -> Iterator[Example]:
    selected = {
        key: sample(field["properties"][key]) for key in field["if"]["required"]
    }
    for key, rule in field["then"]["properties"].items():
        if rule.get("minItems"):
            yield f"conditional empty {key}", False, {**required, **selected, key: []}


def id_pairs(ids: Field) -> Iterator[Example]:
    yield "unknown name", False, "outside-enum"
    yield "unknown ID", False, {"id": max(ids.values()) + 1}
    yield "fractional ID", False, {"id": 1.5}
    yield "invalid name", False, {"name": 1}
    yield "unknown property", False, {"unknownField": 1}
    yield "empty object", True, {}
    if len(ids) > 1:
        name, other = list(ids)[:2]
        yield "conflicting pair", False, {"id": ids[other], "name": name}


def objects(field: Field) -> Iterator[Example]:
    if "properties" in field.get("if", {}):
        yield from conditional(field)
        return
    properties = field.get("properties", {})
    required = {k: sample(properties[k]) for k in field.get("required", [])}
    if "required" in field.get("if", {}):
        yield from conditional_lists(field, required)
    yield "required only", True, required
    for key in required:
        yield f"missing {key}", False, {k: v for k, v in required.items() if k != key}
    extra = field.get("additionalProperties")
    if extra is False:
        yield "unknown property", False, {**required, "unknownField": 1}
    if not properties and isinstance(extra, dict):
        names = field.get("propertyNames", {})
        if "pattern" in names:
            yield "slash in key", False, {"a/b": sample(extra)}
        for key in names.get("not", {}).get("enum", []):
            yield f"forbidden key {key}", False, {key: sample(extra)}
        properties = {"sample": extra}
    for key, child in properties.items():
        for rule, valid, value in examples(child):
            yield f"{key}.{rule}", valid, {**required, key: value}


def examples(field: Field) -> Iterator[Example]:
    match field.get("type"):
        case "object":
            yield "wrong object type", False, []
            if "namedIds" in field:
                yield from id_pairs(field["namedIds"])
            else:
                yield from objects(field)
        case "array":
            yield from arrays(field)
        case _:
            yield from scalar(field)
