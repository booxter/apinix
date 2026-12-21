from apinix_core.contract import Removal, Write
from apinix_core.model import Collection, Reference
from apinix_schema.fields import add_references, properties
from apinix_schema.openapi import RequestFields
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
