from copy import deepcopy

from .manifest import mapping
from .profiles import rows
from .providers import select_template, update_fields
from .reconcile import Settings


def named_items(value: object, field: str) -> dict[str, Settings]:
    result = {}
    for item in rows(value, field):
        name = item.get("name")
        if not isinstance(name, str) or name in result:
            raise ValueError(f"Missing or ambiguous {field} name")
        result[name] = item
    return result


def format_settings(
    current: Settings, desired: Settings, templates: object
) -> Settings:
    result = desired.copy()
    if "specifications" not in result:
        return result

    existing = deepcopy(current.get("specifications", []))
    specifications = named_items(existing, "specifications")
    for name, declaration in mapping(
        result["specifications"], "specifications"
    ).items():
        settings = mapping(declaration, name).copy()
        fields = mapping(settings.pop("fields", {}), "fields")
        spec = specifications.get(name)
        if spec is None or settings.get(
            "implementation", spec.get("implementation")
        ) != spec.get("implementation"):
            spec = select_template(templates, settings)
            spec["name"] = name
            spec.pop("presets", None)
            specifications[name] = spec
        update_fields(spec, fields)
        spec.update(settings)
    result["specifications"] = list(specifications.values())
    return result


def apply_scores(
    profile: Settings, scores: Settings, formats: dict[str, Settings]
) -> list[Settings]:
    existing = deepcopy(profile.get("formatItems", []))
    entries = named_items(existing, "formatItems")
    for name, score in scores.items():
        if name not in formats:
            raise ValueError(f"Unknown custom format: {name}")
        if name not in entries:
            entries[name] = {"format": formats[name]["id"], "name": name}
        entries[name]["score"] = score
    return list(entries.values())
