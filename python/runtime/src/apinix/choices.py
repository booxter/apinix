"""Match choice names exactly, leaving explicit IDs alone."""

from collections import Counter
from collections.abc import Callable, Mapping

from .reconcile import Settings
from .records import mapping


def choice_names(options: list[Settings]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    values = {}
    for option in options:
        name = option.get("name")
        value = option.get("value")
        if not isinstance(name, str) or type(value) is not int:
            raise ValueError("Expected a choice name and integer ID")
        counts[name] += 1
        values[name] = value
    return {name: value for name, value in values.items() if counts[name] == 1}


def resolve_choice(field: str, value: object, names: dict[str, int]) -> int | list[int]:
    def identifier(item: object) -> int:
        if type(item) is int:
            return item
        if not isinstance(item, str) or not item:
            raise TypeError(f"{field}: expected a name or integer ID")
        if item not in names:
            raise ValueError(f"{field}: unknown or ambiguous choice")
        return names[item]

    if isinstance(value, list):
        return [identifier(item) for item in value]
    return identifier(value)


def resolve_choices(
    fields: Mapping[str, object],
    desired: Settings,
    load: Callable[[str], list[Settings]],
) -> Settings:
    """Resolve one entry using only the inventories its names select."""
    inventories: dict[str, dict[str, int]] = {}
    result = desired.copy()
    for key, value in desired.items():
        field = mapping(fields.get(key, {}), key)
        if "dynamicChoices" not in field:
            continue
        choices = mapping(field["dynamicChoices"], key)
        if choices.get("many") and isinstance(value, str):
            # The original wire string is already encoded by the caller.
            continue
        target = str(choices.get("field", key))
        if target != key and target in desired:
            continue
        source = str(choices["source"])
        items = value if isinstance(value, list) else [value]
        if source not in inventories and any(isinstance(item, str) for item in items):
            inventories[source] = choice_names(load(source))
        # Multi-select fields return a list even for a single selection.
        selected = items if field["type"] == "array" else value
        result[target] = resolve_choice(key, selected, inventories.get(source, {}))
    return result
