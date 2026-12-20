from copy import deepcopy

from ..reconcile import Settings
from ..records import indexed, mapping, rows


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


def select_template(
    templates: object, desired: Settings, *, indexer: bool = False
) -> Settings:
    implementation = desired.get("implementation")
    candidates = [
        entry
        for entry in rows(templates, "templates")
        if entry.get("implementation") == implementation
    ]
    if indexer and len(candidates) > 1:
        candidates = tracker_templates(candidates, desired)
    if len(candidates) != 1:
        raise ValueError(f"Missing or ambiguous template for {implementation}")
    return deepcopy(candidates[0])


def update_fields(resource: Settings, desired: Settings) -> dict[str, Settings]:
    fields = named_fields(resource)
    for key, value in desired.items():
        if key not in fields:
            raise ValueError(f"Unknown implementation field: {key}")
        field = fields[key]
        check_field(key, field, value)
        field["value"] = value
    return fields


def check_field(key: str, field: Settings, value: object) -> None:
    if (
        field.get("privacy", "normal") != "normal"
        or field.get("type") == "password"
        or key.casefold() == "apikey"
    ):
        raise ValueError(f"Use secretFiles for {key}")
    if field.get("type") == "checkbox" and not isinstance(value, bool):
        raise TypeError(f"Expected a boolean for {key}")
