def provider_fields(fields: dict[str, dict[str, object]]) -> None:
    if "fields" not in fields or "implementation" not in fields:
        raise ValueError("Expected provider fields and implementation")

    # The live implementation schema supplies the field names and types.
    fields["fields"] = {"type": "object", "additionalProperties": True}
    fields["secretFiles"] = {
        "type": "object",
        "additionalProperties": {"type": "string", "pattern": "^/"},
    }
