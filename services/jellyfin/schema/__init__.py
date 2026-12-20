import json
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI, Reference, Schema

from ..model import Collection, Section
from ..model import Reference as Link
from ..openapi import normalize, request_schema, resolve
from ..validation import validate
from .server import discover


def field(api: OpenAPI, definition: Schema | Reference) -> dict[str, object]:
    model = resolve(api, definition)
    if model.allOf:
        # Swashbuckle wraps a referenced type to attach a field description.
        (base,) = model.allOf
        result = field(api, base)
        if model.description:
            result["description"] = model.description
        return result

    result = normalize(model)
    if model.properties:
        result["additionalProperties"] = False
        properties: dict[str, object] = {}
        for name, child in model.properties.items():
            if resolve(api, child).readOnly:
                continue
            if name in {"ConnectionString", "CertificatePassword", "Password"}:
                properties[name + "File"] = {
                    "type": "string",
                    "pattern": "^/",
                    "secretFor": name,
                    "description": f"Absolute path to a file containing {name}.",
                }
            else:
                properties[name] = field(api, child)
        if model.required:
            result["required"] = [
                key if key in properties else key + "File" for key in model.required
            ]
        result["properties"] = properties
    if isinstance(model.items, (Schema, Reference)):
        result["items"] = field(api, model.items)
    return result


def component(api: OpenAPI, name: str) -> dict[str, object]:
    return field(
        api, Reference.model_validate({"$ref": f"#/components/schemas/{name}"})
    )


def posted(api: OpenAPI, path: str) -> dict[str, object]:
    operation = api.paths[path].post
    if not operation:
        raise ValueError(f"{path}: missing POST")
    body = request_schema(api, operation)
    # Required fields belong to the complete POST body. A declaration only
    # supplies the properties to overlay on the live object.
    result = field(api, body)
    result.pop("required", None)
    return result


def sections(api: OpenAPI, stores: dict[str, str]) -> dict[str, Section]:
    root = "/System/Configuration"
    route = api.paths[root + "/{key}"]
    if not route.get or not route.post:
        raise ValueError("Jellyfin no longer supports named configurations")

    result: dict[str, Section] = {}
    for name, model in stores.items():
        # Branding uses a dedicated DTO to protect the splash screen path.
        if name == "branding":
            continue
        settings = component(api, model)
        settings.pop("required", None)
        path = f"{root}/{name}"
        result[name] = {
            "path": path,
            "write": {"method": "POST", "path": path},
            "settings": settings,
        }
    if "livetv" in result:
        result["livetv"]["lists"] = {"ListingProviders": "Id", "TunerHosts": "Id"}

    result["system"] = {
        "path": root,
        "write": {"method": "POST", "path": root},
        "settings": posted(api, root),
    }
    result["branding"] = {
        "path": "/Branding/Configuration",
        "write": {"method": "POST", "path": root + "/Branding"},
        "settings": posted(api, root + "/Branding"),
    }
    return result


def collection(
    path: str,
    properties: dict[str, object],
    *,
    identity: str = "Name",
    create: bool = True,
    update: bool = True,
) -> Collection:
    return {
        "path": path,
        "identity": identity,
        "pattern": ".+",
        "create": create,
        "update": update,
        "settings": {
            "type": "object",
            "additionalProperties": False,
            "properties": properties,
        },
    }


def object_schema(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError("Expected a Jellyfin schema object")
    return value


def libraries(api: OpenAPI) -> Collection:
    path = "/Library/VirtualFolders"
    body = posted(api, path)
    properties = object_schema(body["properties"])
    result = collection(
        path,
        {
            "collectionType": component(api, "CollectionTypeOptions")
            | {"wire": "CollectionType", "immutable": True},
            "libraryOptions": object_schema(properties["LibraryOptions"])
            | {"wire": "LibraryOptions", "lists": {"TypeOptions": "Type"}},
        },
    )

    result["identifier"] = "ItemId"
    result["insert"] = {
        "method": "POST",
        "path": path,
        "query": {"name": "Name", "collectionType": "CollectionType"},
        "constants": {"refreshLibrary": "true"},
        "project": {"LibraryOptions": "LibraryOptions"},
    }
    result["write"] = {
        "method": "POST",
        "path": path + "/LibraryOptions",
        "project": {"Id": "ItemId", "LibraryOptions": "LibraryOptions"},
    }
    result["settings"]["onCreate"] = {
        "required": ["collectionType", "libraryOptions"],
        "properties": {
            "libraryOptions": {
                "required": ["PathInfos"],
                "properties": {"PathInfos": {"minItems": 1}},
            }
        },
    }
    return result


def display_preferences(api: OpenAPI) -> dict[str, object]:
    preferences = posted(api, "/DisplayPreferences/{displayPreferencesId}")
    properties = object_schema(preferences["properties"])
    for key in ("Client", "Id"):
        properties.pop(key)
    return {
        "type": "object",
        "description": "Display preferences keyed by client and then view ID.",
        "additionalProperties": {
            "type": "object",
            "propertyNames": {"pattern": "^[^/]+$", "not": {"enum": [".", ".."]}},
            "additionalProperties": preferences,
        },
    }


def users(api: OpenAPI) -> Collection:
    policy = posted(api, "/Users/{userId}/Policy")
    preferences = posted(api, "/Users/Configuration")
    result = collection(
        "/Users",
        {
            "policy": policy | {"wire": "Policy"},
            "configuration": preferences | {"wire": "Configuration"},
            "displayPreferences": display_preferences(api),
            "passwordFile": {
                "secretFor": "Password",
                "createOnly": True,
                "type": "string",
                "pattern": "^/",
                "description": (
                    "Absolute path to the initial password. "
                    "Only used when creating an account."
                ),
            },
        },
    )
    result["identifier"] = "Id"
    result["children"] = {
        "displayPreferences": {
            "path": "/DisplayPreferences/{displayPreferencesId}",
            "method": "POST",
            "parentQuery": "userId",
            "groupQuery": "client",
        }
    }
    result["settings"]["onCreate"] = {"required": ["passwordFile"]}
    result["insert"] = {
        "method": "POST",
        "path": "/Users/New",
        "project": {"Name": "Name", "Password": "Password"},
    }
    result["parts"] = {
        "Policy": {
            "method": "POST",
            "path": "/Users/{userId}/Policy",
            "body": "Policy",
        },
        "Configuration": {
            "method": "POST",
            "path": "/Users/Configuration",
            "query": {"userId": "Id"},
            "body": "Configuration",
        },
    }
    references: dict[str, Link] = {}
    for group, model, alias, target in [
        ("policy", policy, "enabledFolderNames", "EnabledFolders"),
        ("configuration", preferences, "orderedViewNames", "OrderedViews"),
    ]:
        properties = object_schema(model["properties"])
        properties[alias] = {
            "type": "array",
            "items": {"type": "string"},
            "description": f"Select {target} by library name.",
        }
        references[f"{group}.{alias}"] = {
            "resource": "libraries",
            "field": target,
            "many": True,
        }
    result["references"] = references
    return result


def resources(api: OpenAPI) -> dict[str, Collection]:
    triggers = posted(api, "/ScheduledTasks/{taskId}/Triggers")
    item = object_schema(triggers["items"])
    item["required"] = ["Type"]
    item["allOf"] = [
        {
            "if": {"properties": {"Type": {"const": kind}}},
            "then": {"required": required},
        }
        for kind, required in {
            "DailyTrigger": ["TimeOfDayTicks"],
            "WeeklyTrigger": ["TimeOfDayTicks", "DayOfWeek"],
            "IntervalTrigger": ["IntervalTicks"],
        }.items()
    ]
    devices = object_schema(posted(api, "/Devices/Options")["properties"])
    plugins = collection(
        "/Plugins",
        {
            "name": {"type": "string", "description": "Package name for installation."},
            "enabled": {"type": "boolean"},
            "configurationFile": {
                "secretFor": "configuration",
                "type": "string",
                "pattern": "^/",
                "description": (
                    "Absolute path to a JSON file containing "
                    "the plugin settings to manage."
                ),
            },
        },
        identity="Id",
    )
    plugins["pattern"] = "[0-9a-f]{32}"
    plugins["kind"] = "plugins"

    tasks = collection(
        "/ScheduledTasks",
        {"triggers": triggers | {"wire": "Triggers"}},
        identity="Key",
        create=False,
    )
    tasks["identifier"] = "Id"
    tasks["write"] = {
        "method": "POST",
        "path": "/ScheduledTasks/{taskId}/Triggers",
        "body": "Triggers",
    }

    device = collection(
        "/Devices/Options",
        {"CustomName": object_schema(devices["CustomName"]) | {"minLength": 1}},
        identity="DeviceId",
    )
    device["settings"]["required"] = ["CustomName"]
    device["keyQuery"] = "id"
    device["insert"] = device["write"] = {
        "method": "POST",
        "path": device["path"],
        "query": {"id": "DeviceId"},
    }

    keys = collection("/Auth/Keys", {}, identity="AppName", update=False)
    keys["envelope"] = "Items"
    keys["identityOnly"] = True
    keys["insert"] = {
        "method": "POST",
        "path": keys["path"],
        "query": {"app": "AppName"},
        "project": {},
    }

    return {
        "libraries": libraries(api),
        "users": users(api),
        "scheduledTasks": tasks,
        "devices": device,
        "apiKeys": keys,
        "plugins": plugins,
    }


def generate(
    executable: Path, release: str, stores: Path
) -> Iterator[tuple[str, dict[str, object]]]:
    api = discover(executable)
    settings = sections(api, json.loads(stores.read_bytes()))
    collections = resources(api)
    validate(api, settings, collections, custom_writes=frozenset({"plugins"}))
    yield (
        "schema.json",
        {
            "version": release,
            "sections": settings,
            "resources": collections,
        },
    )
