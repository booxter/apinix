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
            if handler == "ShareController.createMediaItemShare.bind":
                fields["expiresAt"] = {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Expiry in Unix milliseconds. Zero means no expiry.",
                }
                fields["isDownloadable"] = {"type": "boolean"}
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


def selected(model: object, names: list[str]) -> Schema:
    fields = mapping(mapping(model)["properties"])
    return {name: fields.get(name, {}) for name in names}


def podcast_inputs(paths: dict[str, Schema], schemas: Schema, models: Schema) -> None:
    podcast = mapping(models["podcast"])
    origin = podcast["file"]
    metadata = selected(schemas["PodcastMetadata"], keys(podcast["metadata"]))
    for action in ("create", "update"):
        names = keys(podcast[action])
        if action == "update":
            names = names + keys(podcast["numbers"])
        media = selected(schemas["Podcast"], names)
        media["metadata"] = {"type": "object", "properties": metadata}
        schemas["Podcast" + action.title()] = {
            "type": "object",
            "properties": media,
            "x-apinix-source": origin,
        }
    source = mapping(mapping(models["inputs"])["PodcastController.create.bind"])
    fields: Schema = {name: {} for name in keys(source["fields"])}
    fields["media"] = {"$ref": "#/components/schemas/PodcastCreate"}
    mapping(paths["/api/podcasts"]["post"])["requestBody"] = body(
        fields, source["file"]
    )
    # The item endpoint also accepts book metadata.
    update = mapping(paths["/api/items/{id}/media"]["patch"])
    update["requestBody"] = {
        "content": {
            "application/json": {
                "schema": {
                    "anyOf": [
                        {"$ref": "#/components/schemas/PodcastUpdate"},
                        {"type": "object"},
                    ],
                    "x-apinix-source": origin,
                }
            }
        }
    }


def feed_inputs(paths: dict[str, Schema], feed: Schema) -> None:
    options: Schema = {name: {} for name in keys(feed["options"])}
    options["metadataDetails"] = {
        "type": "object",
        "properties": {name: {} for name in keys(feed["metadata"])},
    }
    for path, methods in paths.items():
        if path.startswith("/api/feeds/") and path.endswith("/open"):
            mapping(methods["post"])["requestBody"] = body(options, feed["file"])


def enrich(paths: dict[str, Schema], schemas: Schema, models: Schema) -> None:
    settings(paths, mapping(models["server"]))
    controller_inputs(paths, models)
    podcast_inputs(paths, schemas, models)
    feed_inputs(paths, mapping(models["feed"]))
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
        ("collections", "collections"),
        ("playlists", "playlists"),
        ("feeds", "feeds"),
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
