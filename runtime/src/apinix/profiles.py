from copy import deepcopy

from .manifest import mapping
from .reconcile import Settings


def rows(value: object, field: str) -> list[Settings]:
    if not isinstance(value, list):
        raise TypeError(f"{field}: expected an array")
    return [mapping(row, field) for row in value]


def choice(item: Settings) -> Settings:
    for key in ("quality", "albumType", "releaseStatus"):
        if item.get(key):
            return mapping(item[key], key)
    # A quality group has its own name and ID.
    return item


def choices(items: list[Settings]) -> dict[str, Settings]:
    result = {}
    for item in items:
        name = choice(item).get("name")
        if not isinstance(name, str) or name in result:
            raise ValueError("Missing or ambiguous profile choice")
        result[name] = item
    return result


def profile_settings(current: Settings, desired: Settings) -> Settings:
    """Keep upstream group IDs and undeclared choices when editing a profile."""
    result = desired.copy()
    if "cutoff" in desired:
        by_name = choices(rows(current.get("items"), "items"))
        cutoff = str(desired["cutoff"])
        if cutoff not in by_name:
            raise ValueError(f"Unknown cutoff: {cutoff}")
        result["cutoff"] = choice(by_name[cutoff])["id"]

    for field in (
        "items",
        "primaryAlbumTypes",
        "secondaryAlbumTypes",
        "releaseStatuses",
    ):
        if field not in desired:
            continue
        items = deepcopy(rows(current.get(field), field))
        available = choices(items)
        selected = []
        for declaration in rows(desired[field], field):
            key = str(declaration["name"])
            if key not in available:
                raise ValueError(f"Unknown or duplicate {field} choice: {key}")
            item = available.pop(key)
            item.update({k: v for k, v in declaration.items() if k != "name"})
            if "allowed" in declaration and item.get("items"):
                for member in rows(item["items"], field):
                    member["allowed"] = declaration["allowed"]
            selected.append(item)
        # Only a complete quality list specifies an ordering.
        result[field] = selected if field == "items" and not available else items
    return result
