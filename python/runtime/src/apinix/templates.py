from collections.abc import Callable
from copy import deepcopy

from apinix_core.contract import FieldLayout

from .masked import MaskedFields
from .reconcile import Settings
from .records import indexed, mapping, rows

type Narrow = Callable[[list[Settings], Settings], list[Settings]]


def select_template(
    layout: FieldLayout,
    templates: object,
    desired: Settings,
    narrow: Narrow | None = None,
) -> Settings:
    selector = layout["selector"]
    implementation = desired.get(selector)
    candidates = [
        item
        for item in rows(templates, "templates")
        if implementation is not None and item.get(selector) == implementation
    ]
    if narrow:
        candidates = narrow(candidates, desired)
    if len(candidates) != 1:
        raise ValueError(f"Missing or ambiguous template for {implementation}")
    result = deepcopy(candidates[0])
    for key in layout.get("omit", []):
        result.pop(key, None)
    return result


type CheckField = Callable[[str, Settings, object], None]


def merge_fields(
    layout: FieldLayout,
    current: Settings,
    desired: Settings,
    check: CheckField | None = None,
    *,
    masked: MaskedFields | None = None,
) -> Settings:
    result = desired.copy()
    if "templateSelector" in layout:
        result.pop(layout["templateSelector"], None)
    selector = layout["selector"]
    if selector in desired and desired[selector] != current.get(selector):
        raise ValueError(f"{selector} differs")
    field = layout["fields"]
    public = mapping(result.pop(field, {}), field)
    private: Settings = {}
    if "secrets" in layout:
        private = mapping(result.pop(layout["secrets"], {}), layout["secrets"])
    if not public and not private:
        return result

    records = deepcopy(current.get(field))
    fields = indexed(records, layout["name"])
    for key, value in public.items():
        if key not in fields:
            raise ValueError(f"Unknown {field} entry: {key}")
        if check:
            check(key, fields[key], value)
        fields[key][layout["value"]] = value
    for key, source in private.items():
        if (
            key in public
            or key not in fields
            or not isinstance(source, str)
            or masked is None
        ):
            raise ValueError(f"Invalid credential field {key}")
        masked.update(key, source, fields[key], layout["value"])
    result[field] = records
    return result


def merge_group(
    layout: FieldLayout,
    current: Settings,
    desired: Settings,
    templates: object,
    check: CheckField | None = None,
) -> Settings:
    group = layout["group"]
    member = layout["member"]
    selector = layout["selector"]
    if group not in desired:
        return desired
    existing = indexed(current.get(group, []), member)
    for name, raw in mapping(desired[group], group).items():
        declaration = mapping(raw, name)
        base = existing.get(name)
        if base is None or declaration.get(selector, base.get(selector)) != base.get(
            selector
        ):
            base = select_template(layout, templates, declaration)
            base[member] = name
        existing[name] = base | merge_fields(layout, base, declaration, check)
    return desired | {group: list(existing.values())}
