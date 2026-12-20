from copy import deepcopy

from .credentials import Credentials
from .manifest import mapping
from .profiles import rows
from .reconcile import Settings


def named_fields(resource: Settings) -> dict[str, Settings]:
    fields = {}
    for field in rows(resource.get("fields"), "fields"):
        name = field.get("name")
        if not isinstance(name, str) or name in fields:
            raise ValueError("Missing or ambiguous field name")
        fields[name] = field
    return fields


def select_template(templates: object, desired: Settings) -> Settings:
    implementation = desired.get("implementation")
    candidates = [
        entry
        for entry in rows(templates, "templates")
        if entry.get("implementation") == implementation
    ]
    # Prowlarr publishes multiple tracker definitions per implementation.
    if len(candidates) > 1:
        definition = mapping(desired.get("fields", {}), "fields").get("definitionFile")
        if definition:
            candidates = [
                entry
                for entry in candidates
                if named_fields(entry).get("definitionFile", {}).get("value")
                == definition
            ]
        else:
            candidates = [
                entry
                for entry in candidates
                if entry.get("name") == f"Generic {implementation}"
            ]
    if len(candidates) != 1:
        raise ValueError(f"Missing or ambiguous template for {implementation}")
    return deepcopy(candidates[0])


def update_fields(resource: Settings, desired: Settings) -> dict[str, Settings]:
    fields = named_fields(resource)
    for key, value in desired.items():
        if key not in fields:
            raise ValueError(f"Unknown implementation field: {key}")
        field = fields[key]
        if (
            field.get("privacy", "normal") != "normal"
            or field.get("type") == "password"
        ):
            raise ValueError(f"Use secretFiles for {key}")
        if field.get("type") == "checkbox" and not isinstance(value, bool):
            raise TypeError(f"Expected a boolean for {key}")
        field["value"] = value
    return fields


def provider_settings(
    label: str,
    current: Settings,
    desired: Settings,
    credentials: Credentials,
    *,
    verify: bool = False,
) -> Settings:
    result = desired.copy()
    if "implementation" in desired and desired["implementation"] != current.get(
        "implementation"
    ):
        raise ValueError(f"{label}: implementation differs")
    public = mapping(result.pop("fields", {}), "fields")
    private = mapping(result.pop("secretFiles", {}), "secretFiles")
    if not public and not private:
        return result

    resource = deepcopy(current)
    fields = update_fields(resource, public)
    for name, source in private.items():
        if name in public or name not in fields or not isinstance(source, str):
            raise ValueError(f"{label}: invalid credential field {name}")
        value = credentials.read(source)
        identifier = current.get("id")
        changed = identifier is None or credentials.changed(
            label, identifier, name, value
        )
        if verify:
            if not fields[name].get("value"):
                raise ValueError(f"{label}: credential {name} missing after update")
        elif changed or not fields[name].get("value"):
            fields[name]["value"] = value
    result["fields"] = resource["fields"]
    return result
