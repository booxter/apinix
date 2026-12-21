"""Attach models only to the handlers that consume them."""

from apinix_schema.components import Schema, mapping


def keys(value: object) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise TypeError("Expected captured property names")
    return value


def body(fields: Schema, source: object) -> Schema:
    schema = {"type": "object", "properties": fields, "x-apinix-source": source}
    return {"content": {"application/json": {"schema": schema}}}


def server_fields(server: Schema) -> Schema:
    if "writable" in server:
        return {key: {} for key in keys(server["writable"])}
    # Before PATCHABLE_SETTINGS_KEYS, update assigned payload keys directly.
    # The stored record also contains fields handled by separate routes (TODO.md).
    separate = {
        "id",
        "tokenSecret",
        "version",
        "buildNumber",
        "sortingPrefixes",
        "backupPath",
        *keys(server["authentication"]),
    }
    return {key: {} for key in keys(server["serialized"]) if key not in separate}


def settings(paths: dict[str, Schema], server: Schema) -> None:
    file = server["file"]
    mapping(paths["/api/settings"]["patch"])["requestBody"] = body(
        server_fields(server), file
    )
    auth: Schema = {key: {} for key in keys(server["authentication"])}
    auth["authActiveAuthMethods"] = {
        "type": "array",
        "items": {"type": "string", "enum": server["methods"]},
    }
    mapping(paths["/api/auth-settings"]["patch"])["requestBody"] = body(auth, file)
    mapping(paths["/api/sorting-prefixes"]["patch"])["requestBody"] = body(
        {"sortingPrefixes": {"type": "array", "items": {"type": "string"}}},
        "server/controllers/MiscController.js",
    )


def controller_inputs(paths: dict[str, Schema], models: Schema) -> None:
    inputs = mapping(models["inputs"])
    user = mapping(models["user"])
    for methods in paths.values():
        for method in ("post", "patch"):
            operation = mapping(methods.get(method, {}))
            handler = mapping(operation.get("x-apinix-source", {})).get("handler")
            if not isinstance(handler, str) or handler not in inputs:
                continue
            source = mapping(inputs[handler])
            fields: Schema = {key: {} for key in keys(source["fields"])}
            if handler.startswith("UserController."):
                fields["type"] = {"type": "string", "enum": user["types"]}
                permissions = {
                    key: {"type": "boolean"}
                    for key in keys(user["permissions"])
                    if key not in fields
                }
                fields["permissions"] = {
                    "type": "object",
                    "properties": permissions,
                    "x-apinix-source": user["file"],
                }
                for name in ("librariesAccessible", "itemTagsSelected"):
                    if name in fields:
                        fields[name] = {"type": "array", "items": {"type": "string"}}
            operation["requestBody"] = body(fields, source["file"])


def enrich(paths: dict[str, Schema], schemas: Schema, models: Schema) -> None:
    settings(paths, mapping(models["server"]))
    controller_inputs(paths, models)
    # The published model combines both library kinds (TODO.md).
    library = mapping(models["library"])
    properties = mapping(mapping(schemas["librarySettings"])["properties"])
    for name in keys(library["book"]) + keys(library["podcast"]):
        properties.setdefault(name, {"x-apinix-source": library["file"]})

    # These lists return records whose IDs are UUIDs from the database models.
    for path, envelope in (
        ("users", "users"),
        ("api-keys", "apiKeys"),
        ("custom-metadata-providers", "providers"),
    ):
        if "/api/" + path not in paths:
            continue
        operation = mapping(paths["/api/" + path]["get"])
        record = {"type": "object", "properties": {"id": {"type": "string"}}}
        response = body(
            {envelope: {"type": "array", "items": record}},
            operation["x-apinix-source"],
        )
        operation["responses"] = {"200": {"description": envelope, **response}}
