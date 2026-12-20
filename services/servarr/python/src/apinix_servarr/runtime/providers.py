from apinix.reconcile import Settings
from apinix.records import indexed, mapping
from apinix_servarr.shared import is_secret


def named_fields(resource: Settings) -> dict[str, Settings]:
    return indexed(resource.get("fields"))


def tracker_templates(candidates: list[Settings], desired: Settings) -> list[Settings]:
    if "templateName" in desired:
        candidates = [
            item for item in candidates if item.get("name") == desired["templateName"]
        ]
    definition = mapping(desired.get("fields", {}), "fields").get("definitionFile")
    if definition is not None:
        candidates = [
            entry
            for entry in candidates
            if named_fields(entry).get("definitionFile", {}).get("value") == definition
        ]
    if len(candidates) > 1:
        raise ValueError(
            "Ambiguous indexer template. Set templateName or fields.definitionFile."
        )
    return candidates


def check_field(key: str, field: Settings, value: object) -> None:
    if is_secret(field.get("type"), field.get("privacy", "normal")):
        raise ValueError(f"Use secretFiles for {key}")
    if field.get("type") == "checkbox" and not isinstance(value, bool):
        raise TypeError(f"Expected a boolean for {key}")
