from dataclasses import dataclass
from typing import Literal

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..model import Collection, Reference
from ..openapi import request_model, writable_fields
from .discovery import CollectionRoute, collection_route, writable_collections
from .profiles import profile_fields, scores
from .providers import provider_fields
from .specifications import specification_fields


@dataclass(frozen=True)
class Policy:
    identity: str | tuple[str, ...]
    pattern: str = ".+"
    fallback: tuple[str, ...] = ()
    kind: Literal["provider", "profile", "specifications"] | None = None
    after: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()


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
# Sonarr v3 accepts writes but always returns a fixed deprecated profile.
DEPRECATED = {"languageprofile"}


COLLECTIONS = {
    "delayprofile": Policy(("tags",)),
    "importlistexclusion": Policy(("tvdbId",), fallback=("foreignId",)),
    # Radarr inherits provider fields here but its mapper only persists movie data.
    "exclusions": Policy(("tmdbId",)),
    "remotepathmapping": Policy(("host", "remotePath")),
    "releaseprofile": Policy("name", fallback=("required", "ignored")),
    "autotagging": Policy("name", kind="specifications"),
    "customfilter": Policy(("type", "label")),
    "appprofile": Policy("name"),
    "indexerproxy": Policy(
        "name",
        kind="provider",
        exclude=("link", "onHealthIssue", "includeHealthWarnings"),
    ),
    "metadata": Policy("name", kind="provider"),
    "downloadclient": Policy("name", kind="provider"),
    "notification": Policy("name", kind="provider"),
    "connection": Policy("name", kind="provider"),
    "indexer": Policy("name", kind="provider"),
    "applications": Policy("name", kind="provider"),
    "importlist": Policy("name", kind="provider", after=("rootfolder",)),
    # Servarr stores labels in lowercase. Use the common portable alphabet.
    "tag": Policy("label", "[a-z0-9-]+"),
    # Title is editable and weight is derived from the built-in quality.
    "qualitydefinition": Policy("quality.name", exclude=("quality", "weight")),
    "qualityprofile": Policy("name", kind="profile"),
    "customformat": Policy("name", kind="specifications"),
    "metadataprofile": Policy("name", kind="profile"),
    "rootfolder": Policy(
        "path",
        "/[^/]+(/[^/]+)*",
        exclude=("accessible", "freeSpace", "totalSpace", "unmappedFolders", "isEmpty"),
    ),
}


def add_references(resource: Collection, fields: dict[str, dict[str, object]]) -> None:
    for key in list(fields):
        if key in {"tags", "defaultTags", "excludedTags", "indexerIds"}:
            alias = key.removesuffix("s").removesuffix("Id") + "Names"
            target = "indexer" if key == "indexerIds" else "tag"
            fields[alias] = {
                "type": "array",
                "items": {"type": "string", "minLength": 1},
                "uniqueItems": True,
            }
        elif key.endswith("ProfileId") or key in {"downloadClientId", "indexerId"}:
            alias = key.removesuffix("Id")
            target = alias.removeprefix("default").lower()
            if target not in COLLECTIONS:
                continue
            fields[alias] = {"type": "string", "minLength": 1}
        else:
            continue

        resource.setdefault("references", {})[alias] = Reference(
            resource=target, field=key, many=fields[alias]["type"] == "array"
        )


type Fields = dict[str, dict[str, object]]


def collection_identity(
    path: str, route: CollectionRoute, policy: Policy
) -> str | list[str]:
    identity = policy.identity
    keys = (identity,) if isinstance(identity, str) else identity
    if policy.fallback and keys[0] not in (route.model.properties or {}):
        identity = keys = policy.fallback
    for field in keys:
        if field.split(".")[0] not in (route.model.properties or {}):
            raise ValueError(f"{path}: missing identity {field}")

    return identity if isinstance(identity, str) else list(identity)


def adjust_fields(name: str, fields: Fields) -> Fields:
    if name == "delayprofile":
        fields["order"]["minimum"] = 1
    if name == "exclusions":
        return {key: fields[key] for key in ("tmdbId", "movieTitle", "movieYear")}
    if name == "releaseprofile":
        # Older APIs also accept comma-separated strings but return arrays.
        for key in ("required", "ignored"):
            if fields.get(key) == {}:
                fields[key] = {"type": "array", "items": {"type": "string"}}

    return fields


def add_template(
    api: OpenAPI, resource: Collection, route: CollectionRoute, fields: Fields
) -> None:
    path = resource["path"]
    kind = resource["kind"]
    template = path + "/schema"
    if template not in api.paths or not api.paths[template].get:
        raise ValueError(f"Missing resource template: {template}")
    resource["template"] = template
    model = request_model(api, route.write)
    if kind == "specifications":
        resource["variant"] = {
            "discriminator": "implementation",
            "fields": "fields",
            "name": "name",
            "value": "value",
            "group": "specifications",
            "member": "name",
            "omit": ["presets"],
        }
        fields["specifications"] = specification_fields(api, model)
    elif kind == "provider":
        resource["variant"] = {
            "discriminator": "implementation",
            "fields": "fields",
            "name": "name",
            "value": "value",
            "secrets": "secretFiles",
        }
        provider_fields(api, model, fields)
    elif kind == "profile":
        profile_fields(api, model, fields)
        if "formatItems" in fields:
            del fields["formatItems"]
            fields["scores"] = scores(api, model)
            resource["requires"] = {"scores": "customformat"}


def describe_collection(
    api: OpenAPI, name: str, path: str, policy: Policy, route: CollectionRoute
) -> Collection:
    identity = collection_identity(path, route, policy)
    fields = adjust_fields(name, writable_fields(api, route.write))
    if isinstance(identity, str):
        if route.create and fields.get(identity, {}).get("type") != "string":
            raise ValueError(f"{path}: missing string identity {identity}")
        fields.pop(identity, None)
    for key in ("id", *policy.exclude):
        fields.pop(key, None)

    resource = Collection(
        path=path,
        identity=identity,
        pattern=policy.pattern,
        create=route.create,
        update=route.update,
        settings={
            "type": "object",
            "properties": fields,
            "additionalProperties": False,
        },
    )
    resource["identifier"] = "id"
    if route.create:
        resource["insert"] = {"method": "POST", "path": path}
    if route.update:
        resource["write"] = {"method": "PUT", "path": path + "/{id}"}
    if route.paged:
        resource["envelope"] = "records"
        resource["pagination"] = {
            "query": "page",
            "page": "page",
            "total": "totalRecords",
        }
    if policy.after:
        resource["after"] = list(policy.after)
    if policy.kind:
        resource["kind"] = policy.kind
        add_template(api, resource, route, fields)
    add_references(resource, fields)
    return resource


def collections(api: OpenAPI, version: int) -> dict[str, Collection]:
    resources = {}
    for name, policy in COLLECTIONS.items():
        path = f"/api/v{version}/{name}"
        route = collection_route(api, path)
        if not route:
            continue
        resources[name] = describe_collection(api, name, path, policy, route)

    # Compare the emitted inventory with upstream, including update-only routes.
    candidates = writable_collections(api, version)
    unknown = candidates - resources.keys() - LIBRARY - ACTIONS - DEPRECATED
    if unknown:
        raise ValueError(
            f"Unclassified API v{version} collections: {', '.join(sorted(unknown))}"
        )
    return resources
