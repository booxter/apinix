from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict

from openapi_pydantic.v3.v3_0 import OpenAPI

from .formats import format_specifications, scores
from .openapi import collection_model, request_model, writable_fields
from .profiles import profile_fields
from .providers import provider_fields


class Section(TypedDict):
    path: str
    settings: dict[str, object]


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
        route = api.paths.get(path)
        if not route:
            continue
        item = api.paths.get(path + "/{id}")
        update = item.put if item else None
        write = route.post or update
        if not route.get or not write:
            raise ValueError(f"{path}: expected a list and a write operation")

        model = collection_model(api, route.get)
        identity = policy.identity
        if identity.split(".")[0] not in (model.properties or {}):
            raise ValueError(f"{path}: missing identity {identity}")

        fields = writable_fields(api, write)
        if route.post and fields.get(identity, {}).get("type") != "string":
            raise ValueError(f"{path}: missing string identity {identity}")
        for key in ("id", identity, *policy.exclude):
            fields.pop(key, None)

        resources[name] = Collection(
            path=path,
            identity=identity,
            pattern=policy.pattern,
            create=route.post is not None,
            update=update is not None,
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
            model = request_model(api, write)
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


def specifications(source: Path, application: str) -> dict[int, Path]:
    """Find the API versions shipped in one application's source tree."""
    prefix = f"{application}.Api.V"
    versions = {}
    for path in source.glob(f"{prefix}*/openapi.json"):
        suffix = path.parent.name.removeprefix(prefix)
        if suffix.isdecimal():
            versions[int(suffix)] = path

    if not versions:
        raise ValueError(f"No versioned {application} OpenAPI documents in {source}")
    return versions


def discover(api: OpenAPI, version: int) -> dict[str, Section]:
    prefix = f"/api/v{version}/"
    sections: dict[str, Section] = {}
    for path, route in api.paths.items():
        if not path.startswith(prefix) or not route.get:
            continue

        group, _, name = path.removeprefix(prefix).partition("/")
        if group not in {"config", "settings"} or not name or "/" in name:
            continue
        # Both names cover credentials and settings that can sever our connection.
        if name in {"host", "general"}:
            continue

        update_path = path + "/{id}"
        update = api.paths.get(update_path)
        if not update or not update.put:
            continue

        try:
            fields = writable_fields(api, update.put)
        except (TypeError, ValueError) as error:
            raise ValueError(f"PUT {update_path}: {error}") from error

        # The ID comes from the live resource and selects the PUT target.
        fields.pop("id", None)
        if not fields:
            continue
        if name in sections:
            raise ValueError(
                f"Conflicting settings routes: {sections[name]['path']} and {path}"
            )

        sections[name] = {
            "path": path,
            "settings": {
                "type": "object",
                "properties": fields,
                "additionalProperties": False,
            },
        }

    if not sections:
        raise ValueError(f"No writable settings found under {prefix}")
    return sections
