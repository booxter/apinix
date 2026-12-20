from dataclasses import dataclass, field
from typing import Literal

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..contract import Variant, Write
from ..fields import Fields, reference_field
from ..model import Collection, CollectionOptions, Reference
from ..openapi import request_model, writable_fields
from ..resources import collection
from .discovery import CollectionRoute, collection_route, writable_collections
from .profiles import profile_fields, scores
from .providers import provider_fields
from .specifications import specification_fields


@dataclass(frozen=True)
class Policy:
    identity: str | tuple[str, ...]
    pattern: str = ".+"
    fallback: tuple[str, ...] = ()
    kind: (
        Literal["provider", "profile", "specifications", "delay", "indexer"] | None
    ) = None
    after: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    include: tuple[str, ...] = ()
    constraints: Fields = field(default_factory=dict)
    defaults: Fields = field(default_factory=dict)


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
    "delayprofile": Policy(
        ("tags",), kind="delay", constraints={"order": {"minimum": 1}}
    ),
    "importlistexclusion": Policy(("tvdbId",), fallback=("foreignId",)),
    # Radarr inherits provider fields here but its mapper only persists movie data.
    "exclusions": Policy(("tmdbId",), include=("tmdbId", "movieTitle", "movieYear")),
    "remotepathmapping": Policy(("host", "remotePath")),
    # Older APIs accept strings here but return arrays.
    "releaseprofile": Policy(
        "name",
        fallback=("required", "ignored"),
        defaults={
            key: {"type": "array", "items": {"type": "string"}}
            for key in ("required", "ignored")
        },
    ),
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
    "indexer": Policy("name", kind="indexer"),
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
            many = True
        elif key.endswith("ProfileId") or key in {"downloadClientId", "indexerId"}:
            alias = key.removesuffix("Id")
            target = alias.removeprefix("default").lower()
            if target not in COLLECTIONS:
                continue
            many = False
        else:
            continue

        link = Reference(resource=target, field=key, many=many)
        fields[alias] = reference_field(link, nonempty=True, unique=True)
        resource.setdefault("references", {})[alias] = link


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


def adjust_fields(policy: Policy, fields: Fields) -> Fields:
    if policy.include:
        fields = {key: fields[key] for key in policy.include}
    for key in ("id", *policy.exclude):
        fields.pop(key, None)
    for key, constraints in policy.constraints.items():
        fields[key].update(constraints)
    for key, default in policy.defaults.items():
        if fields.get(key) == {}:
            fields[key] = default.copy()
    return fields


def variant() -> Variant:
    return {
        "discriminator": "implementation",
        "fields": "fields",
        "name": "name",
        "value": "value",
    }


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
            **variant(),
            "group": "specifications",
            "member": "name",
            "omit": ["presets"],
        }
        fields["specifications"] = specification_fields(api, model)
    elif kind in {"provider", "indexer"}:
        resource["variant"] = {**variant(), "secrets": "secretFiles"}
        provider_fields(api, model, fields)
    elif kind == "profile":
        profile_fields(api, model, fields)
        if "formatItems" in fields:
            del fields["formatItems"]
            fields["scores"] = scores(api, model)
            resource["requires"] = {"scores": "customformat"}


def describe_collection(
    api: OpenAPI, path: str, policy: Policy, route: CollectionRoute
) -> Collection:
    identity = collection_identity(path, route, policy)
    fields = adjust_fields(policy, writable_fields(api, route.write))
    if isinstance(identity, str):
        if route.create and fields.get(identity, {}).get("type") != "string":
            raise ValueError(f"{path}: missing string identity {identity}")
        fields.pop(identity, None)

    options = CollectionOptions(identifier="id")
    if route.create:
        options["insert"] = {"method": "POST", "path": path}
    write = Write(method="PUT", path=path + "/{id}") if route.update else None
    resource = collection(
        path, identity, fields, pattern=policy.pattern, write=write, **options
    )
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
        if policy.kind != "delay":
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
        resources[name] = describe_collection(api, path, policy, route)

    # Compare the emitted inventory with upstream, including update-only routes.
    candidates = writable_collections(api, version)
    unknown = candidates - resources.keys() - LIBRARY - ACTIONS - DEPRECATED
    if unknown:
        raise ValueError(
            f"Unclassified API v{version} collections: {', '.join(sorted(unknown))}"
        )
    return resources
