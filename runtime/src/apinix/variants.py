from collections.abc import Callable
from copy import deepcopy

from .contract import Variant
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
) -> Settings:
    result = desired.copy()
    selector = variant["discriminator"]
    if selector in desired and desired[selector] != current.get(selector):
        raise ValueError(f"{selector} differs")
    field = variant["fields"]
    public = mapping(result.pop(field, {}), field)
    if not public:
        return result

    records = deepcopy(current.get(field))
    fields = indexed(records, variant["name"])
    for key, value in public.items():
        if key not in fields:
            raise ValueError(f"Unknown {field} entry: {key}")
        if check:
            check(key, fields[key], value)
        fields[key][variant["value"]] = value
    result[field] = records
    return result
