from collections.abc import Callable
from copy import deepcopy

from .contract import Variant
from .masked import Credentials
from .reconcile import Settings
from .records import indexed, mapping, rows

type Narrow = Callable[[list[Settings], Settings], list[Settings]]


def select_template(
    variant: Variant, templates: object, desired: Settings, narrow: Narrow | None = None
) -> Settings:
    selector = variant["discriminator"]
    choice = desired.get(selector)
    candidates = [
        item
        for item in rows(templates, "templates")
        if choice is not None and item.get(selector) == choice
    ]
    if len(candidates) > 1 and narrow:
        candidates = narrow(candidates, desired)
    if len(candidates) != 1:
        raise ValueError(f"Missing or ambiguous template for {choice}")
    result = deepcopy(candidates[0])
    for key in variant.get("omit", []):
        result.pop(key, None)
    return result


type CheckField = Callable[[str, Settings, object], None]


def merge_fields(
    variant: Variant,
    current: Settings,
    desired: Settings,
    check: CheckField | None = None,
    *,
    credentials: Credentials | None = None,
    label: str = "",
    identifier: object = None,
    verify: bool = False,
) -> Settings:
    result = desired.copy()
    selector = variant["discriminator"]
    if selector in desired and desired[selector] != current.get(selector):
        raise ValueError(f"{selector} differs")
    field = variant["fields"]
    public = mapping(result.pop(field, {}), field)
    private: Settings = {}
    if "secrets" in variant:
        private = mapping(result.pop(variant["secrets"], {}), variant["secrets"])
    if not public and not private:
        return result

    records = deepcopy(current.get(field))
    fields = indexed(records, variant["name"])
    for key, value in public.items():
        if key not in fields:
            raise ValueError(f"Unknown {field} entry: {key}")
        if check:
            check(key, fields[key], value)
        fields[key][variant["value"]] = value
    for key, source in private.items():
        if (
            key in public
            or key not in fields
            or not isinstance(source, str)
            or not credentials
            or not label
        ):
            raise ValueError(f"{label}: invalid credential field {key}")
        secret = credentials.read(source)
        changed = identifier is None or credentials.changed(
            label, identifier, key, secret
        )
        stored = fields[key].get(variant["value"])
        if verify:
            if not stored:
                raise ValueError(f"{label}: credential {key} missing after update")
        elif changed or not stored:
            fields[key][variant["value"]] = secret
    result[field] = records
    return result


def merge_group(
    variant: Variant,
    current: Settings,
    desired: Settings,
    templates: object,
    check: CheckField | None = None,
) -> Settings:
    group = variant["group"]
    member = variant["member"]
    selector = variant["discriminator"]
    if group not in desired:
        return desired
    existing = indexed(current.get(group, []), member)
    for name, raw in mapping(desired[group], group).items():
        declaration = mapping(raw, name)
        base = existing.get(name)
        if base is None or declaration.get(selector, base.get(selector)) != base.get(
            selector
        ):
            base = select_template(variant, templates, declaration)
            base[member] = name
        existing[name] = base | merge_fields(variant, base, declaration, check)
    return desired | {group: list(existing.values())}
