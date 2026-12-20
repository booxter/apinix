from openapi_pydantic.v3.v3_0 import OpenAPI, Reference, Schema

from apinix_schema.openapi import normalize, resolve

# These describe the implementation or server state, not user settings.
SERVER_FIELDS = {
    "implementationName",
    "configContract",
    "infoLink",
    "message",
    "presets",
    "testCommand",
    "indexerUrls",
    "legacyUrls",
    "definitionName",
    "description",
    "encoding",
    "capabilities",
    "added",
    "status",
    "sortName",
    "listOrder",
    "listType",
    "minRefreshInterval",
    "protocol",
    "privacy",
}


def provider_fields(
    api: OpenAPI, model: Schema, fields: dict[str, dict[str, object]]
) -> None:
    if "fields" not in fields or "implementation" not in fields:
        raise ValueError("Expected provider fields and implementation")

    for key in list(fields):
        if key in SERVER_FIELDS or key.startswith("supports"):
            del fields[key]

    # The live implementation schema supplies the field names and types.
    fields["fields"] = {"type": "object", "additionalProperties": True}
    fields["secretFiles"] = {
        "type": "object",
        "additionalProperties": {"type": "string", "pattern": "^/"},
    }
    for key, field in fields.items():
        if field.get("type") != "array":
            continue
        array = resolve(api, (model.properties or {})[key])
        if isinstance(array.items, (Schema, Reference)):
            field["items"] = normalize(resolve(api, array.items))
