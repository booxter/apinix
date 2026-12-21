"""Constraints checked inside controllers and fields returned by list handlers."""

from apinix_schema.components import Schema
from apinix_schema.enrich import child, credential, request
from apinix_schema.fields import properties

IDENTIFIER: Schema = {"type": "string", "minLength": 1}
MEMBER: Schema = {
    "type": "object",
    "properties": {"libraryItemId": IDENTIFIER, "episodeId": IDENTIFIER},
    "required": ["libraryItemId"],
}


def membership(paths: dict[str, Schema], name: str, field: str, item: Schema) -> None:
    path = "/api/" + name
    create = request(paths, path)
    create["required"] = ["name", "libraryId"]
    if name == "collections":
        create["required"] = ["name", "libraryId", "books"]
    for route, method in (
        (path, "post"),
        (path + "/{id}", "patch"),
        (path + "/{id}/batch/add", "post"),
        (path + "/{id}/batch/remove", "post"),
    ):
        if route not in paths:
            raise ValueError(f"Missing membership route: {route}")
        model = request(paths, route, method)
        fields = properties(model)
        fields[field].update(type="array", items=item)
        if route == path and name == "collections":
            fields[field]["minItems"] = 1
        for key in ("libraryId", "name", "description"):
            if key in fields:
                fields[key]["type"] = "string"
    if name == "playlists":
        update = properties(request(paths, path + "/{id}", "patch"))
        for key in ("libraryId", "userId"):
            update[key]["readOnly"] = True


def libraries(paths: dict[str, Schema]) -> None:
    create = properties(request(paths, "/api/libraries"))
    update = properties(request(paths, "/api/libraries/{id}", "patch"))
    # LibraryController assigns the next position on creation.
    create.pop("displayOrder")
    path = {"type": "string", "minLength": 1}
    names = {"fullPath": path, "path": path}
    by_path = [{"required": [name]} for name in names]
    create["folders"] = {
        "type": "array",
        "items": {"type": "object", "properties": names, "anyOf": by_path},
    }
    update["folders"] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": names | {"id": {"$ref": "#/components/schemas/folderId"}},
            "anyOf": [*by_path, {"required": ["id"]}],
        },
    }


def accounts(paths: dict[str, Schema]) -> None:
    for path, method in (("/api/users", "post"), ("/api/users/{id}", "patch")):
        model = request(paths, path, method)
        for name in ("username", "email", "password"):
            properties(model)[name]["type"] = "string"
        properties(model)["isActive"]["type"] = "boolean"
        credential(model, "password")
    request(paths, "/api/users")["required"] = ["username", "password"]

    create = request(paths, "/api/api-keys")
    create["required"] = ["name", "userId"]
    properties(create)["name"] = IDENTIFIER
    properties(create)["expiresIn"] = {
        "type": "number",
        "minimum": 0,
        "description": "Lifetime in seconds.",
    }
    for model in (create, request(paths, "/api/api-keys/{id}", "patch")):
        properties(model)["isActive"] = {"type": "boolean"}
        properties(model)["userId"] = IDENTIFIER


def annotate(paths: dict[str, Schema], schemas: Schema) -> None:
    libraries(paths)
    accounts(paths)
    membership(paths, "collections", "books", IDENTIFIER)
    membership(paths, "playlists", "items", MEMBER)
    credential(child(schemas, "EmailSettings"), "pass")
    child(schemas, "urls", "items")["format"] = "password"
    credential(request(paths, "/api/auth-settings", "patch"), "authOpenIDClientSecret")

    provider = request(paths, "/api/custom-metadata-providers")
    provider["required"] = ["name", "url", "mediaType"]
    credential(provider, "authHeaderValue")
    for key in properties(provider).values():
        key["type"] = "string"

    share = request(paths, "/api/share/mediaitem")
    share["required"] = ["slug", "expiresAt", "mediaItemType", "mediaItemId"]
    properties(share)["mediaItemType"] = {
        "type": "string",
        "enum": ["book", "podcastEpisode"],
    }
    properties(share)["mediaItemId"] = IDENTIFIER
    properties(share)["slug"] = {"type": "string", "format": "password"}


RECORDS = {
    "users": ("users", "User"),
    "api-keys": ("apiKeys", "ApiKey"),
    "custom-metadata-providers": ("providers", "CustomMetadataProvider"),
    "collections": ("collections", "Collection"),
    "playlists": ("playlists", "Playlist"),
    "feeds": ("feeds", "Feed"),
}


def record_schema(models: Schema, name: str) -> Schema:
    record = child(models, "records", name)
    keys = record["fields"]
    if not isinstance(keys, list) or "id" not in keys:
        raise ValueError(f"Missing {name} identifier")
    fields: Schema = {key: {} for key in keys}
    fields["id"] = {"type": "string"}
    if name == "Feed":
        fields["entityType"] = {
            "type": "string",
            "enum": child(models, "feed")["kinds"],
        }
        fields["entityId"] = {"type": "string"}
    if name == "ApiKey":
        fields["userId"] = {"type": "string"}
        fields["isActive"] = {"type": "boolean"}
    if name == "Playlist":
        fields["items"] = {"type": "array", "items": MEMBER}
    if name == "Collection":
        fields["books"] = {
            "type": "array",
            "items": {"type": "object", "properties": {"id": IDENTIFIER}},
        }
    if name == "User":
        fields["token"] = {"type": "string", "format": "password"}
    if name == "CustomMetadataProvider":
        fields["authHeaderValue"] = {"type": "string", "format": "password"}
    return {"type": "object", "properties": fields, "x-apinix-source": record["file"]}


def response(operation: Schema, key: str, model: Schema) -> None:
    schema = {"type": "object", "properties": {key: model}}
    content = {"application/json": {"schema": schema}}
    operation["responses"] = {"200": {"description": key, "content": content}}


def responses(paths: dict[str, Schema], models: Schema) -> None:
    for path, (key, name) in RECORDS.items():
        record = record_schema(models, name)
        response(
            child(paths, "/api/" + path, "get"), key, {"type": "array", "items": record}
        )
    issued = record_schema(models, "ApiKey")
    properties(issued)["apiKey"] = {"type": "string", "format": "password"}
    response(child(paths, "/api/api-keys", "post"), "apiKey", issued)
