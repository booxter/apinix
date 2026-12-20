import json
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI, Reference, RequestBody, Schema

from ..openapi import normalize, resolve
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
    if not operation or not isinstance(operation.requestBody, RequestBody):
        raise ValueError(f"{path}: missing POST body")
    body = operation.requestBody.content["application/json"].media_type_schema
    if not body:
        raise ValueError(f"{path}: missing JSON schema")
    # Required fields belong to the complete POST body. A declaration only
    # supplies the properties to overlay on the live object.
    result = field(api, body)
    result.pop("required", None)
    return result


def sections(api: OpenAPI, stores: dict[str, str]) -> dict[str, object]:
    root = "/System/Configuration"
    route = api.paths[root + "/{key}"]
    if not route.get or not route.post:
        raise ValueError("Jellyfin no longer supports named configurations")

    result: dict[str, object] = {}
    for name, model in stores.items():
        # Branding uses a dedicated DTO to protect the splash screen path.
        if name == "branding":
            continue
        settings = component(api, model)
        settings.pop("required", None)
        result[name] = {"path": f"{root}/{name}", "settings": settings}

    result["system"] = {"path": root, "settings": posted(api, root)}
    result["branding"] = {
        "path": "/Branding/Configuration",
        "writePath": root + "/Branding",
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
) -> dict[str, object]:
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


def libraries(api: OpenAPI) -> dict[str, object]:
    path = "/Library/VirtualFolders"
    body = posted(api, path)
    properties = body["properties"]
    assert isinstance(properties, dict)
    return collection(
        path,
        {
            "collectionType": component(api, "CollectionTypeOptions"),
            "libraryOptions": properties["LibraryOptions"],
        },
    )


def display_preferences(api: OpenAPI) -> dict[str, object]:
    preferences = posted(api, "/DisplayPreferences/{displayPreferencesId}")
    properties = preferences["properties"]
    assert isinstance(properties, dict)
    for key in ("Client", "Id"):
        properties.pop(key)
    return {
        "type": "object",
        "description": "Display preferences keyed by client and then view ID.",
        "additionalProperties": {"type": "object", "additionalProperties": preferences},
    }


def users(api: OpenAPI) -> dict[str, object]:
    policy = posted(api, "/Users/{userId}/Policy")
    preferences = posted(api, "/Users/Configuration")
    result = collection(
        "/Users",
        {
            "policy": policy,
            "configuration": preferences,
            "displayPreferences": display_preferences(api),
            "passwordFile": {
                "type": "string",
                "pattern": "^/",
                "description": "Absolute path to the initial password. Only used when creating an account.",
            },
        },
    )
    references = {}
    for group, model, alias, target in [
        ("policy", policy, "enabledFolderNames", "EnabledFolders"),
        ("configuration", preferences, "orderedViewNames", "OrderedViews"),
    ]:
        properties = model["properties"]
        assert isinstance(properties, dict)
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


def resources(api: OpenAPI) -> dict[str, object]:
    triggers = posted(api, "/ScheduledTasks/{taskId}/Triggers")
    devices = posted(api, "/Devices/Options")["properties"]
    assert isinstance(devices, dict)
    plugins = collection(
        "/Plugins",
        {
            "name": {"type": "string", "description": "Package name for installation."},
            "enabled": {"type": "boolean"},
            "configurationFile": {
                "type": "string",
                "pattern": "^/",
                "description": "Absolute path to a JSON file containing the plugin settings to manage.",
            },
        },
        identity="Id",
    )
    plugins["pattern"] = "[0-9a-f]{32}"
    return {
        "libraries": libraries(api),
        "users": users(api),
        "scheduledTasks": collection(
            "/ScheduledTasks",
            {"triggers": triggers},
            identity="Key",
            create=False,
        ),
        "devices": collection(
            "/Devices/Options",
            {"CustomName": devices["CustomName"]},
            identity="DeviceId",
        ),
        "apiKeys": collection("/Auth/Keys", {}, identity="AppName", update=False),
        "plugins": plugins,
    }


def generate(
    executable: Path, release: str, stores: Path
) -> Iterator[tuple[str, dict[str, object]]]:
    api = discover(executable)
    yield (
        "schema.json",
        {
            "version": release,
            "sections": sections(api, json.loads(stores.read_bytes())),
            "resources": resources(api),
        },
    )
