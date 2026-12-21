from apinix_core.contract import Removal, Write
from apinix_core.model import Collection, Reference
from apinix_schema.fields import add_references, object_schema, properties
from apinix_schema.openapi import RequestFields, protect
from apinix_schema.resources import allow_removal, collection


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
    media = fields.component("PodcastUpdate")
    properties(media).pop("lastEpisodeCheck", None)
    options["media"] = media
    model["onCreate"] = {
        "required": ["libraryId", "media"],
        "properties": {"media": {"required": ["metadata"]}},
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
    options["entityType"] = {
        "type": "string",
        "enum": ["libraryItem", "collection", "series"],
    }
    options["entityId"] = {"type": "string"}
    options["replace"] = {"type": "boolean"}
    model["onCreate"] = {"required": ["entityType", "entityId", "serverAddress"]}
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
    protect(model, "slug")
    options["replace"] = {"type": "boolean"}
    model["onCreate"] = {"required": ["slugFile", "expiresAt"]}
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
    identifier: dict[str, object] = {"type": "string", "minLength": 1}
    if name == "collections":
        options["books"] = {"type": "array", "items": identifier, "uniqueItems": True}
    else:
        item = object_schema(
            {"libraryItemId": identifier, "episodeId": identifier},
            required=["libraryItemId"],
        )
        # The server deletes a playlist when its last member is removed.
        options["items"] = {
            "type": "array",
            "items": item,
            "uniqueItems": True,
            "minItems": 1,
        }
    model["onCreate"] = {"required": ["libraryId"]}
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
