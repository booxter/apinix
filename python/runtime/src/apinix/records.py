from collections import Counter

from .reconcile import Settings, overlay


def mapping(value: object, name: str) -> Settings:
    if not isinstance(value, dict):
        raise TypeError(f"{name}: expected an object")
    return value


def rows(value: object, field: str) -> list[Settings]:
    if not isinstance(value, list):
        raise TypeError(f"{field}: expected an array")
    return [mapping(row, field) for row in value]


def choice_names(options: list[Settings]) -> Settings:
    counts = Counter(str(item["name"]) for item in options)
    return {
        str(item["name"]): item["value"]
        for item in options
        if counts[str(item["name"])] == 1
    }


def indexed(value: object, identity: str = "name") -> dict[str, Settings]:
    result = {}
    for row in rows(value, identity):
        key: object = row
        for part in identity.split("."):
            key = mapping(key, identity).get(part)
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Missing or ambiguous {identity}")
        result[key] = row
    return result


def merge_entries(current: object, desired: object, identity: str) -> list[Settings]:
    """Use declared membership and order, preserving fields by identity."""
    previous = indexed(current, identity)
    return [
        overlay(previous.get(key, {}), entry)
        for key, entry in indexed(desired, identity).items()
    ]


def merge_lists(
    current: Settings, desired: Settings, identities: dict[str, str]
) -> Settings:
    result = desired.copy()
    for name, identity in identities.items():
        if name in desired:
            result[name] = merge_entries(current.get(name, []), desired[name], identity)
    return result
