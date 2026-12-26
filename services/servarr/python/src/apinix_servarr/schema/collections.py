from dataclasses import dataclass
from typing import Literal

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import FieldLayout, Write
from apinix_core.model import Collection, CollectionOptions, Reference
from apinix_schema.fields import Fields, add_references, object_schema, properties
from apinix_schema.openapi import request_model, writable_fields
from apinix_schema.resources import collection
from apinix_schema.validation import check_coverage

from .discovery import CollectionRoute, collection_route, writable_collections
from .profiles import profile_fields, profile_languages, scores
from .specifications import specification_fields


@dataclass(frozen=True)
class Policy:
    identity: str | tuple[str, ...]
    fallback: tuple[str, ...] = ()
    kind: (
        Literal["provider", "profile", "specifications", "delay", "indexer"] | None
    ) = None
    unordered: tuple[str, ...] = ()
    defaults_only: bool = False
    after: tuple[str, ...] = ()


# Library contents and operational actions are outside configuration management.
LIBRARY = {
    "album",
    "artist",
    "trackfile",
    "movie",
    "moviefile",
    "collection",
    "series",
    "episode",
    "episodefile",
}
ACTIONS = {"command", "manualimport", "release", "search"}


COLLECTIONS = {
    "delayprofile": Policy(("tags",), kind="delay", unordered=("tags",)),
    "languageprofile": Policy("name", defaults_only=True),
    "importlistexclusion": Policy(("tvdbId",), fallback=("foreignId",)),
    "exclusions": Policy(("tmdbId",)),
    "remotepathmapping": Policy(("host", "remotePath")),
    "releaseprofile": Policy("name", fallback=("required", "ignored")),
    "autotagging": Policy("name", kind="specifications"),
    "customfilter": Policy(("type", "label")),
    "appprofile": Policy("name", defaults_only=True),
    "indexerproxy": Policy("name", kind="provider"),
    "metadata": Policy("name", kind="provider"),
    "downloadclient": Policy("name", kind="provider"),
    "notification": Policy("name", kind="provider"),
    "connection": Policy("name", kind="provider"),
    "indexer": Policy("name", kind="indexer"),
    "applications": Policy("name", kind="provider"),
    "importlist": Policy("name", kind="provider", after=("rootfolder",)),
    "tag": Policy("label"),
    "qualitydefinition": Policy("quality.name"),
    "qualityprofile": Policy("name", kind="profile"),
    "customformat": Policy("name", kind="specifications"),
    "metadataprofile": Policy("name", kind="profile"),
    "rootfolder": Policy("path"),
}


REFERENCES = {
    "tagNames": Reference(resource="tag", field="tags", many=True),
    "defaultTagNames": Reference(resource="tag", field="defaultTags", many=True),
    "excludedTagNames": Reference(resource="tag", field="excludedTags", many=True),
    "indexerNames": Reference(resource="indexer", field="indexerIds", many=True),
    **{
        alias: Reference(
            resource=alias.removeprefix("default").lower(),
            field=alias + "Id",
            many=False,
        )
        for alias in (
            "indexer",
            "downloadClient",
            "appProfile",
            "qualityProfile",
            "metadataProfile",
            "defaultQualityProfile",
            "defaultMetadataProfile",
        )
    },
}


def collection_identity(
    path: str, route: CollectionRoute, policy: Policy
) -> str | list[str]:
    identity = policy.identity
    keys = (identity,) if isinstance(identity, str) else identity
    if policy.fallback and keys[0] not in (route.model.properties or {}):
        identity = keys = policy.fallback
    for key in keys:
        if key.split(".")[0] not in (route.model.properties or {}):
            raise ValueError(f"{path}: missing identity {key}")

    return identity if isinstance(identity, str) else list(identity)


def add_provider_fields(fields: Fields) -> None:
    if "fields" not in fields or "implementation" not in fields:
        raise ValueError("Expected provider fields and implementation")

    # The selected implementation supplies the field names and types.
    fields["fields"] = {"type": "object", "additionalProperties": True}
    fields["secretFiles"] = {
        "type": "object",
        "additionalProperties": {"type": "string", "pattern": "^/"},
    }


def field_layout() -> FieldLayout:
    return {
        "selector": "implementation",
        "fields": "fields",
        "name": "name",
        "value": "value",
    }


def add_template(
    api: OpenAPI, resource: Collection, route: CollectionRoute, fields: Fields
) -> None:
    kind = resource["kind"]
    resource["templatePath"] = resource["path"] + "/schema"
    model = request_model(api, route.write)
    if kind == "specifications":
        resource["fieldLayout"] = {
            **field_layout(),
            "group": "specifications",
            "member": "name",
            "omit": ["presets"],
        }
        fields["specifications"] = specification_fields(api, model)
    elif kind in {"provider", "indexer"}:
        resource["fieldLayout"] = {
            **field_layout(),
            "secrets": "secretFiles",
        }
        add_provider_fields(fields)
        if kind == "indexer":
            resource["fieldLayout"]["templateSelector"] = "templateName"
            fields["templateName"] = {
                "type": "string",
                "description": "Template name for a new indexer.",
            }
    elif kind == "profile":
        profile_fields(api, model, fields)
        if "formatItems" in fields:
            del fields["formatItems"]
            fields["scores"] = scores(api, model)
            resource["requires"] = {"scores": "customformat"}


def delay_order(resource: Collection, fields: Fields) -> None:
    # Servarr keeps the untagged profile last. Apinix moves an explicitly
    # ranked prefix ahead of the remaining profiles after creation.
    resource["rankField"] = "order"
    fields["order"]["minimum"] = 1
    resource["settings"]["if"] = {"required": ["order"]}
    resource["settings"]["then"] = {
        "properties": {"tags": {"minItems": 1}, "tagNames": {"minItems": 1}}
    }


def describe_collection(
    api: OpenAPI, path: str, policy: Policy, route: CollectionRoute
) -> Collection:
    identity = collection_identity(path, route, policy)
    fields = writable_fields(api, route.write)
    fields.pop("id", None)
    if isinstance(identity, str):
        if route.create and fields.get(identity, {}).get("type") != "string":
            raise ValueError(f"{path}: missing string identity {identity}")
        fields.pop(identity, None)

    options = CollectionOptions(identifier="id")
    if policy.unordered:
        options["unorderedIdentity"] = list(policy.unordered)
    if route.create:
        options["insert"] = {"method": "POST", "path": path}
    write = Write(method="PUT", path=path + "/{id}") if route.update else None
    resource = collection(
        path,
        identity,
        object_schema(fields),
        write=write,
        **options,
    )
    if route.paged:
        resource["pagination"] = {
            "query": "page",
            "page": "page",
            "total": "totalRecords",
        }
    if policy.after:
        resource["after"] = list(policy.after)
    if policy.kind:
        resource["kind"] = policy.kind
        if policy.kind == "delay":
            delay_order(resource, fields)
        else:
            add_template(api, resource, route, fields)
    links = {
        alias: link for alias, link in REFERENCES.items() if link["field"] in fields
    }
    if links:
        resource["references"] = links
        add_references(fields, links, nonempty=True, unique=True)
    return resource


def collections(api: OpenAPI, version: int) -> dict[str, Collection]:
    resources = {}
    for name, policy in COLLECTIONS.items():
        path = f"/api/v{version}/{name}"
        route = collection_route(api, path)
        if not route:
            continue
        resources[name] = describe_collection(api, path, policy, route)
        if name == "qualityprofile":
            fields = properties(resources[name]["settings"])
            if "language" in fields:
                fields["language"]["namedIds"] = profile_languages(api, version)

    # Compare the emitted inventory with upstream, including update-only routes.
    candidates = writable_collections(api, version)
    check_coverage(
        f"API v{version} collections",
        candidates,
        set(resources),
        set(LIBRARY),
        set(ACTIONS),
    )
    return resources
