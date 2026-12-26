"""Project the translated model into the declaration format used by editors."""

from jsonschema import Draft7Validator

from apinix_core import validation
from apinix_core.contract import FieldLayout
from apinix_core.model import Collection, FieldsByImplementation, FieldSchema

from .choices import choice_names
from .records import mapping, rows

KEYWORDS = frozenset(Draft7Validator.META_SCHEMA["properties"])


def standard_keywords(field: FieldSchema) -> FieldSchema:
    """Copy schema keywords without filtering property names or literal data."""
    result = {key: value for key, value in field.items() if key in KEYWORDS}
    if "example" in field:
        result["examples"] = [field["example"]]
    return result


def closed[T](properties: dict[str, T]) -> FieldSchema:
    return {"type": "object", "properties": properties, "additionalProperties": False}


def field_schema(field: FieldSchema) -> FieldSchema:
    if "reference" in field or "dynamicChoices" in field:
        choice = {"anyOf": [{"type": "integer"}, {"type": "string", "minLength": 1}]}
        if field.get("type") == "array":
            return {"anyOf": [choice, {"type": "array", "items": choice}]}
        return choice
    if "selectOptions" in field:
        options = rows(field["selectOptions"], "choices")
        values = [item["value"] for item in options]
        choice = {"enum": [*values, *choice_names(options)]}
        return {"anyOf": [choice, {"type": "array", "items": choice}]}
    if field.get("type") == "any":
        return {}
    result = standard_keywords(field)
    if "items" in field:
        result["items"] = field_schema(mapping(field["items"], "items"))
    return result


def exclusive_sources(fields: str, secrets: str, keys: set[str]) -> FieldSchema:
    return {
        "if": {"required": [fields, secrets]},
        "then": {
            "allOf": [
                {
                    "not": {
                        "properties": {
                            fields: {"required": [key]},
                            secrets: {"required": [key]},
                        }
                    }
                }
                for key in sorted(keys)
            ]
        },
    }


def implementation_rules(
    layout: FieldLayout,
    fields_by_implementation: FieldsByImplementation,
    *,
    embedded: bool = False,
) -> list[FieldSchema]:
    selector = layout["selector"]
    fields = layout["fields"]
    rules: list[FieldSchema] = []
    sensitive = set()
    file_fields = set()
    for name, selected_fields in fields_by_implementation.items():
        public = {}
        private = {}
        for key, field in selected_fields.items():
            if embedded and field.get("type") == "secret":
                public[key] = {"type": "string", "minLength": 1}
            elif field.get("type") == "secret":
                sensitive.add(key)
            else:
                public[key] = field_schema(field)
            if field.get("type") in {"secret", "string", "any"}:
                private[key] = {"type": "string", "pattern": "^/"}
        constraints = {fields: closed(public)}
        if "secrets" in layout and not embedded:
            constraints[layout["secrets"]] = closed(private)
            file_fields.update(private)
        rules.append(
            {
                "if": {
                    "required": [selector],
                    "properties": {selector: {"const": name}},
                },
                "then": {"properties": constraints},
            }
        )
    if file_fields:
        rules.append(exclusive_sources(fields, layout["secrets"], file_fields))
    if sensitive and "secrets" in layout:
        # Plugins can add implementations. Allow unknown fields, but keep any
        # field marked secret by a known implementation out of inline settings.
        rules.append(
            {
                "if": {
                    "required": [selector],
                    "properties": {selector: {"enum": list(fields_by_implementation)}},
                },
                "else": {
                    "properties": {
                        fields: {"propertyNames": {"not": {"enum": sorted(sensitive)}}}
                    }
                },
            }
        )
    return rules


def implementation_schema(definition: Collection, *, embedded: bool) -> FieldSchema:
    layout = definition["fieldLayout"]
    condition: FieldSchema = {
        "allOf": implementation_rules(
            layout, definition["fieldsByImplementation"], embedded=embedded
        )
    }
    if embedded and "secrets" in layout:
        condition["not"] = {"required": [layout["secrets"]]}
    if "group" in layout:
        condition = {
            "properties": {layout["group"]: {"additionalProperties": condition}}
        }
    return condition


def identity_rules(definition: Collection) -> list[FieldSchema]:
    identity = definition["identity"]
    required = set(identity) if isinstance(identity, list) else set()
    required.difference_update(definition.get("optionalIdentity", []))
    rules: list[FieldSchema] = []
    for path, ref in definition.get("references", {}).items():
        *parents, alias = path.split(".")
        target = ref["field"]
        if not parents and target in required:
            required.remove(target)
            rules.append({"oneOf": [{"required": [alias]}, {"required": [target]}]})
            continue
        rule: FieldSchema = {"not": {"required": [alias, target]}}
        for parent in reversed(parents):
            rule = {"properties": {parent: rule}}
        rules.append(rule)
    if required:
        rules.append({"required": sorted(required)})
    return rules


def named_id_schema(field: FieldSchema, ids: FieldSchema) -> FieldSchema:
    if field["type"] != "object":
        return {"enum": [*ids, *ids.values()]}
    # Each partial object must agree with at least one complete pair.
    pairs = [
        {"properties": {"name": {"const": name}, "id": {"const": identifier}}}
        for name, identifier in ids.items()
    ]
    return {"anyOf": [{"enum": list(ids)}, {**field, "anyOf": pairs}]}


def settings_schema(schema: FieldSchema, *, embedded: bool = False) -> FieldSchema:
    result = standard_keywords(schema)
    # Draft 7 treats int32 as an annotation, including on array items.
    if schema.get("format") == "int32":
        result.setdefault("minimum", -(2**31))
        result.setdefault("maximum", 2**31 - 1)
    if "properties" in schema:
        properties = {}
        for key, raw in mapping(schema["properties"], "properties").items():
            field = mapping(raw, key)
            if embedded and "secretFor" in field:
                properties[key.removesuffix("File")] = {
                    "type": "string",
                    "minLength": 1,
                }
            else:
                properties[key] = settings_schema(field, embedded=embedded)
        result["properties"] = properties
    for key in ("items", "additionalProperties"):
        child = schema.get(key)
        if isinstance(child, dict):
            result[key] = settings_schema(child, embedded=embedded)
    if "namedIds" in schema:
        return named_id_schema(result, mapping(schema["namedIds"], "namedIds"))
    return result


def entry_schema(definition: Collection, *, private: bool = False) -> FieldSchema:
    schema = settings_schema(definition["settings"], embedded=private)
    rules = identity_rules(definition)
    if "remove" in definition:
        identity = definition["identity"]
        allowed = identity if isinstance(identity, list) else []
        rules.append(
            {
                "anyOf": [
                    {"properties": {"absent": {"const": False}}},
                    {"propertyNames": {"enum": ["absent", *allowed]}},
                ]
            }
        )
    if "fieldLayout" in definition:
        rules.append(implementation_schema(definition, embedded=private))
    return {**schema, "allOf": rules} if rules else schema


def collection_schema(definition: Collection) -> FieldSchema:
    item = entry_schema(definition)
    if definition.get("ordered"):
        return {"type": "array", "items": item, "uniqueItems": True}
    # Some regex engines match $ immediately before a final newline.
    names = {"pattern": f"^(?:{definition['pattern']})$", "not": {"pattern": r"[\r\n]"}}
    if definition.get("fixedKeys"):
        return {"allOf": [item, {"propertyNames": names}]}
    return {"type": "object", "propertyNames": names, "additionalProperties": item}


FILE_PATH = {"type": "string", "pattern": "^/"}
RESOURCE_FILE = {
    **closed(
        {"path": FILE_PATH, "format": {"enum": ["yaml", "json"], "default": "yaml"}}
    ),
    "required": ["path"],
}


def declaration_schema(model: FieldSchema) -> FieldSchema:
    sections = mapping(model["sections"], "sections")
    resources = mapping(model["resources"], "resources")
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        **(
            exclusive_sources("resources", "resourceFiles", set(resources))
            if resources
            else {}
        ),
        **closed(
            {
                "settings": closed(
                    {
                        name: settings_schema(
                            validation.section(name, spec)["settings"]
                        )
                        for name, spec in sections.items()
                    }
                ),
                "resources": closed(
                    {
                        name: collection_schema(validation.collection(name, spec))
                        for name, spec in resources.items()
                    }
                ),
                "resourceFiles": closed(
                    {name: {"oneOf": [FILE_PATH, RESOURCE_FILE]} for name in resources}
                ),
            }
        ),
    }
