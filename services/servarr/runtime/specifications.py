from copy import deepcopy

from ..reconcile import Settings
from ..records import indexed, mapping
from .providers import select_template, update_fields


def specification_settings(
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
