from collections.abc import Callable
from copy import deepcopy

from .contract import Variant
from .reconcile import Settings
from .records import rows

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
