"""Project the translated model into the declaration format used by editors."""

from apinix_core import validation
from apinix_core.contract import Variant
from apinix_core.model import Collection, FieldSchema, Implementations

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


def variant_rules(variant: Variant, templates: Implementations) -> list[FieldSchema]:
    selector = variant["discriminator"]
    fields = variant["fields"]
    rules: list[FieldSchema] = []
    sensitive = set()
    for name, template in templates.items():
        public = {}
        private = {}
        for key, field in template.items():
            if field.get("type") == "secret":
                sensitive.add(key)
            else:
                public[key] = field_schema(field)
            if field.get("type") in {"secret", "string", "any"}:
                private[key] = {"type": "string", "pattern": "^/"}
        constraints = {fields: closed(public)}
        if "secrets" in variant:
            constraints[variant["secrets"]] = closed(private)
        rules.append(
            {
                "if": {
                    "required": [selector],
                    "properties": {selector: {"const": name}},
                },
                "then": {"properties": constraints},
            }
        )
    if sensitive and "secrets" in variant:
        # Unknown implementations may be supplied by plugins. Keep them open,
        # but never accept a known secret inline without a matching template.
        rules.append(
            {
                "if": {
                    "required": [selector],
                    "properties": {selector: {"enum": list(templates)}},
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
    variant = definition.get("variant")
    templates = definition.get("implementations")
    if not variant or not templates:
        return schema
    condition: FieldSchema = {"allOf": variant_rules(variant, templates)}
    if "group" in variant:
        condition = {
            "properties": {variant["group"]: {"additionalProperties": condition}}
        }
    return {**schema, "allOf": [condition]}


def collection_schema(definition: Collection) -> FieldSchema:
    item = entry_schema(definition)
    if definition.get("ordered"):
        return {"type": "array", "items": item}
    names = {"pattern": f"^(?:{definition['pattern']})$"}
    if definition.get("keyed"):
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
