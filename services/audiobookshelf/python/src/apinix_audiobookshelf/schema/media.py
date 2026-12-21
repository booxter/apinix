from apinix_core.contract import Removal, Write
from apinix_core.model import Collection, Reference
from apinix_schema.fields import add_references, properties
from apinix_schema.openapi import RequestFields, array_item, resolve
from apinix_schema.resources import allow_removal, collection, read_model


def library_reference(model: dict[str, object]) -> dict[str, Reference]:
    links = {
        "libraryName": Reference(resource="libraries", field="libraryId", many=False)
    }
    add_references(properties(model), links)
    properties(model)["libraryId"]["immutable"] = True
    return links


def podcasts(fields: RequestFields) -> Collection:
    path = "/api/podcasts"
    model = fields.posted(path)
    options = properties(model)
    options.pop("path")
    options["folderId"]["immutable"] = True
    required = options["media"]["required"]
    media = fields.component("PodcastUpdate")
    properties(media).pop("lastEpisodeCheck", None)
    options["media"] = media
    model["onCreate"] = {
        "required": fields.creation_fields(path, "path", "folderId"),
        "properties": {"media": {"required": required}},
    }
    resource = collection(
        "/api/libraries",
        "path",
        model,
        pattern="/.+",
        envelope="libraries",
        identifier="id",
        kind="podcasts",
        references=library_reference(model),
        insert=Write(method="POST", path=path),
        write=Write(method="PATCH", path="/api/items/{id}/media", body="media"),
    )
    allow_removal(resource, Removal(method="DELETE", path="/api/items/{id}"))
    return resource


def feeds(fields: RequestFields) -> Collection:
    model = fields.posted("/api/feeds/item/{itemId}/open")
    options = properties(model)
    options.pop("slug")
    envelope = read_model(fields.api, "/api/feeds")
    feeds = resolve(fields.api, (envelope.properties or {})["feeds"])
    record = properties(fields.field(array_item(fields.api, feeds)))
    for key in ("entityType", "entityId"):
        options[key] = record[key]
    options["replace"] = {"type": "boolean"}
    model["onCreate"] = {
        "required": [
            "entityType",
            "entityId",
            *fields.creation_fields("/api/feeds/item/{itemId}/open", "slug"),
        ]
    }
    resource = collection(
        "/api/feeds",
        "slug",
        model,
        envelope="feeds",
        identifier="id",
        kind="feeds",
    )
    # The entity kind selects the open route. Only close takes a feed ID.
    resource["create"] = True
    resource["update"] = True
    allow_removal(resource, Removal(method="POST", path="/api/feeds/{id}/close"))
    return resource


def shares(fields: RequestFields) -> Collection:
    model = fields.posted("/api/share/mediaitem")
    options = properties(model)
    # Resolve the book ID from the library item. The public episode endpoint
    # opens a playback session, so it cannot be used for readback.
    options.pop("mediaItemType")
    options.pop("mediaItemId")
    options["replace"] = {"type": "boolean"}
    model["onCreate"] = {
        "required": fields.creation_fields(
            "/api/share/mediaitem", "mediaItemType", "mediaItemId"
        )
    }
    resource = collection(
        "/api/items/{id}",
        "libraryItemId",
        model,
        identifier="id",
        kind="shares",
    )
    resource["create"] = True
    resource["update"] = True
    allow_removal(resource, Removal(method="DELETE", path="/api/share/mediaitem/{id}"))
    return resource


def membership(fields: RequestFields, name: str) -> Collection:
    path = "/api/" + name
    model = fields.posted(path)
    options = properties(model)
    options.pop("name")
    members = "books" if name == "collections" else "items"
    options[members]["uniqueItems"] = True
    if name == "playlists":
        # Removing the last member deletes the playlist.
        options[members]["minItems"] = 1
    required = fields.creation_fields(path, "name")
    model["onCreate"] = {"required": required}
    # Existing collections can be emptied. The minimum only applies at creation.
    if name == "collections":
        minimum = options[members].pop("minItems")
        model["onCreate"] = {
            "required": required,
            "properties": {members: {"minItems": minimum}},
        }
    return collection(
        path,
        "name",
        model,
        envelope=name,
        identifier="id",
        kind="membership",
        references=library_reference(model),
        partial=True,
        insert=Write(method="POST", path=path),
        write=Write(method="PATCH", path=path + "/{id}", omit=["libraryId"]),
    )
