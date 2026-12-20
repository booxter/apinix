from copy import deepcopy

from ..collections import Lookup
from ..reconcile import Settings
from ..records import indexed, mapping, rows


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


def profile_choices(current: Settings, desired: Settings) -> Settings:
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


def prepare_profile(
    current: Settings, desired: Settings, requires: dict[str, str], lookup: Lookup
) -> Settings:
    fields = profile_choices(current, desired)
    if "scores" not in fields:
        return fields

    scores = mapping(fields.pop("scores"), "scores")
    entries = indexed(deepcopy(current.get("formatItems", [])))
    for name, score in scores.items():
        identifier = lookup(requires["scores"], name)
        if name not in entries:
            entries[name] = {"format": identifier, "name": name}
        entries[name]["score"] = score
    fields["formatItems"] = list(entries.values())
    return fields
