from copy import deepcopy

from ..client import MissingResource
from ..reconcile import Settings
from ..records import indexed, mapping
from .providers import select_template, update_fields


def format_settings(
    current: Settings, desired: Settings, templates: object
) -> Settings:
    result = desired.copy()
    if "specifications" not in result:
        return result

    existing = deepcopy(current.get("specifications", []))
    specifications = indexed(existing)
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
    entries = indexed(existing)
    for name, score in scores.items():
        if name not in formats:
            raise MissingResource(f"Unknown custom format: {name}")
        if name not in entries:
            entries[name] = {"format": formats[name]["id"], "name": name}
        entries[name]["score"] = score
    return list(entries.values())
