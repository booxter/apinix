from dataclasses import dataclass
from typing import NotRequired

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..openapi import request_model, writable_fields
from .discovery import Section, collection_route
from .formats import format_specifications, scores
from .profiles import profile_fields
from .providers import provider_fields


class Collection(Section):
    identity: str
    pattern: str
    create: bool
    update: bool
    template: NotRequired[str]
    provider: NotRequired[bool]
    references: NotRequired[dict[str, str]]


@dataclass(frozen=True)
class Policy:
    identity: str
    pattern: str = ".+"
    exclude: tuple[str, ...] = ()


PROVIDERS = (
    "downloadclient",
    "notification",
    "connection",
    "indexer",
    "applications",
    "importlist",
)

COLLECTIONS = {
    **{name: Policy("name") for name in PROVIDERS},
    # Servarr stores labels in lowercase. Use the common portable alphabet.
    "tag": Policy("label", "[a-z0-9-]+"),
    # Title is editable and weight is derived from the built-in quality.
    "qualitydefinition": Policy("quality.name", exclude=("quality", "weight")),
    "qualityprofile": Policy("name"),
    "customformat": Policy("name"),
    "metadataprofile": Policy("name"),
    "rootfolder": Policy(
        "path",
        "/[^/]+(/[^/]+)*",
        exclude=("accessible", "freeSpace", "totalSpace", "unmappedFolders", "isEmpty"),
    ),
}


def collections(api: OpenAPI, version: int) -> dict[str, Collection]:
    resources = {}
    for name, policy in COLLECTIONS.items():
        path = f"/api/v{version}/{name}"
        route = collection_route(api, path)
        if not route:
            continue
        identity = policy.identity
        if identity.split(".")[0] not in (route.model.properties or {}):
            raise ValueError(f"{path}: missing identity {identity}")

        fields = writable_fields(api, route.write)
        if route.create and fields.get(identity, {}).get("type") != "string":
            raise ValueError(f"{path}: missing string identity {identity}")
        for key in ("id", identity, *policy.exclude):
            fields.pop(key, None)

        resources[name] = Collection(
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
        if name in PROVIDERS or name in {
            "qualityprofile",
            "metadataprofile",
            "customformat",
        }:
            template = path + "/schema"
            if template not in api.paths or not api.paths[template].get:
                raise ValueError(f"Missing resource template: {template}")
            resources[name]["template"] = template
            model = request_model(api, route.write)
            if name == "customformat":
                fields["specifications"] = format_specifications(api, model)
            elif name in PROVIDERS:
                resources[name]["provider"] = True
                provider_fields(api, model, fields)
            else:
                profile_fields(api, model, fields)
                if "formatItems" in fields:
                    del fields["formatItems"]
                    fields["scores"] = scores(api, model)

        for key in list(fields):
            if key in {"tags", "defaultTags"}:
                alias = key.removesuffix("s") + "Names"
                fields[alias] = {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "uniqueItems": True,
                }
                resources[name].setdefault("references", {})[alias] = "tag"
            elif key.endswith("ProfileId") or key == "downloadClientId":
                target = key.removesuffix("Id").removeprefix("default").lower()
                if target in COLLECTIONS:
                    alias = key.removesuffix("Id")
                    fields[alias] = {"type": "string", "minLength": 1}
                    resources[name].setdefault("references", {})[alias] = target

    return resources
