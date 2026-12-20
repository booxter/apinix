from ..reconcile import Settings
from ..records import indexed, mapping


def named_fields(resource: Settings) -> dict[str, Settings]:
    return indexed(resource.get("fields"))


def tracker_templates(candidates: list[Settings], desired: Settings) -> list[Settings]:
    # Prowlarr publishes multiple tracker definitions per implementation.
    definition = mapping(desired.get("fields", {}), "fields").get("definitionFile")
    if definition:
        return [
            entry
            for entry in candidates
            if named_fields(entry).get("definitionFile", {}).get("value") == definition
        ]

    generic = f"Generic {desired.get('implementation')}"
    matches = [entry for entry in candidates if entry.get("name") == generic]
    if matches:
        return matches

    # Some indexers name their base template after the definition itself.
    return [
        entry
        for entry in candidates
        if entry.get("definitionName") and entry.get("name") == entry["definitionName"]
    ]


def check_field(key: str, field: Settings, value: object) -> None:
    if (
        field.get("privacy", "normal") != "normal"
        or field.get("type") == "password"
        or key.casefold() == "apikey"
    ):
        raise ValueError(f"Use secretFiles for {key}")
    if field.get("type") == "checkbox" and not isinstance(value, bool):
        raise TypeError(f"Expected a boolean for {key}")
