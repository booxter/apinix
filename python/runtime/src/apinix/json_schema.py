"""Project the translated model into the declaration format used by editors."""

from apinix_core import validation
from apinix_core.contract import FieldLayout
from apinix_core.model import Collection, FieldsByImplementation, FieldSchema

from .records import choice_names, mapping, rows


def closed[T](properties: dict[str, T]) -> FieldSchema:
    return {"type": "object", "properties": properties, "additionalProperties": False}


def field_schema(field: FieldSchema) -> FieldSchema:
    if "reference" in field:
        return {"anyOf": [{"type": "integer"}, {"type": "string", "minLength": 1}]}
    if "selectOptions" in field:
        options = rows(field["selectOptions"], "choices")
        values = [item["value"] for item in options]
        choice = {"enum": [*values, *choice_names(options)]}
        return {"anyOf": [choice, {"type": "array", "items": choice}]}
    if field.get("type") == "any":
        return {}
    if "items" in field:
        return {**field, "items": field_schema(mapping(field["items"], "items"))}
    return field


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
    layout: FieldLayout, fields_by_implementation: FieldsByImplementation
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
            if field.get("type") == "secret":
                sensitive.add(key)
            else:
                public[key] = field_schema(field)
            if field.get("type") in {"secret", "string", "any"}:
                private[key] = {"type": "string", "pattern": "^/"}
        constraints = {fields: closed(public)}
        if "secrets" in layout:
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


def implementation_schema(definition: Collection) -> FieldSchema:
    layout = definition["fieldLayout"]
    condition: FieldSchema = {
        "allOf": implementation_rules(layout, definition["fieldsByImplementation"])
    }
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


def named_id_schema(field: FieldSchema) -> FieldSchema:
    ids = mapping(field["namedIds"], "namedIds")
    if field["type"] != "object":
        return {"enum": [*ids, *ids.values()]}
    # Each partial object must agree with at least one complete pair.
    pairs = [
        {"properties": {"name": {"const": name}, "id": {"const": identifier}}}
        for name, identifier in ids.items()
    ]
    model = {key: value for key, value in field.items() if key != "namedIds"}
    return {"anyOf": [{"enum": list(ids)}, {**model, "anyOf": pairs}]}


def settings_schema(schema: FieldSchema) -> FieldSchema:
    properties = mapping(schema.get("properties", {}), "properties")
    named = {
        key: named_id_schema(field)
        for key, field in properties.items()
        if isinstance(field, dict) and "namedIds" in field
    }
    return {**schema, "properties": properties | named} if named else schema


def entry_schema(definition: Collection) -> FieldSchema:
    schema = settings_schema(definition["settings"])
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
        rules.append(implementation_schema(definition))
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


def declaration_schema(model: FieldSchema) -> FieldSchema:
    sections = mapping(model["sections"], "sections")
    resources = mapping(model["resources"], "resources")
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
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
            }
        ),
    }
