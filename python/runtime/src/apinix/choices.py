"""Match choice names exactly, leaving explicit IDs alone."""

from collections import Counter

from .reconcile import Settings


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
