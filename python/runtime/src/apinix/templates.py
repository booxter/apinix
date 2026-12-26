from collections.abc import Callable
from copy import deepcopy

from apinix_core.contract import FieldLayout

from .credentials import Embedded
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


# A live template may mark a field private even for an unknown implementation.
type CheckField = Callable[[str, Settings, object], bool]


def embedded_field(
    masked: MaskedFields | None, key: str, value: object, record: Settings, target: str
) -> None:
    if not masked or not masked.private:
        raise ValueError(f"Use secretFiles for {key}")
    if not isinstance(value, str):
        raise TypeError("Expected a string credential")
    masked.update(key, Embedded(value), record, target)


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
    secrets = layout.get("secrets")
    private = mapping(result.pop(secrets, {}), secrets) if secrets else {}
    if not public and not private:
        return result

    records = deepcopy(current.get(field))
    fields = indexed(records, layout["name"])
    for key, value in public.items():
        if key not in fields:
            raise ValueError(f"Unknown {field} entry: {key}")
        sensitive = check(key, fields[key], value) if check else False
        if sensitive or (masked and key in masked.secret_fields):
            embedded_field(masked, key, value, fields[key], layout["value"])
        else:
            fields[key][layout["value"]] = value
    for key, source in private.items():
        if key not in fields or masked is None:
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
