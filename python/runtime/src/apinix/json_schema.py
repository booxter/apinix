"""Project the translated model into the declaration format used by editors."""

from apinix_core import validation
from apinix_core.contract import FieldLayout
from apinix_core.model import Collection, FieldsByImplementation, FieldSchema

from .records import mapping, rows


def closed[T](properties: dict[str, T]) -> FieldSchema:
    return {"type": "object", "properties": properties, "additionalProperties": False}


def field_schema(field: FieldSchema) -> FieldSchema:
    if "reference" in field:
        return {"anyOf": [{"type": "integer"}, {"type": "string", "minLength": 1}]}
    if "selectOptions" in field:
        choice = {
            "enum": [item["value"] for item in rows(field["selectOptions"], "choices")]
        }
        return {"anyOf": [choice, {"type": "array", "items": choice}]}
    if field.get("type") == "any":
        return {}
    if "items" in field:
        return {**field, "items": field_schema(mapping(field["items"], "items"))}
    return field


def implementation_rules(
    layout: FieldLayout, fields_by_implementation: FieldsByImplementation
) -> list[FieldSchema]:
    selector = layout["selector"]
    fields = layout["fields"]
    rules: list[FieldSchema] = []
    sensitive = set()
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
        rules.append(
            {
                "if": {
                    "required": [selector],
                    "properties": {selector: {"const": name}},
                },
                "then": {"properties": constraints},
            }
        )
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


def entry_schema(definition: Collection) -> FieldSchema:
    schema = definition["settings"]
    layout = definition.get("fieldLayout")
    fields_by_implementation = definition.get("fieldsByImplementation")
    if not layout or not fields_by_implementation:
        return schema
    condition: FieldSchema = {
        "allOf": implementation_rules(layout, fields_by_implementation)
    }
    if "group" in layout:
        condition = {
            "properties": {layout["group"]: {"additionalProperties": condition}}
        }
    return {**schema, "allOf": [condition]}


def collection_schema(definition: Collection) -> FieldSchema:
    item = entry_schema(definition)
    if definition.get("ordered"):
        return {"type": "array", "items": item}
    names = {"pattern": f"^(?:{definition['pattern']})$"}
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
                        name: validation.section(name, spec)["settings"]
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
