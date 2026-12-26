"""Translate Audiobookshelf's discovered API offline."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Removal, Write
from apinix_core.model import Section
from apinix_schema.components import mapping
from apinix_schema.fields import properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import allow_removal, identify, settings_section
from apinix_schema.validation import validate

from .coverage import check_routes
from .media import feeds, membership, podcasts, shares
from .openapi import discover as discover
from .resources import api_keys, libraries, notifications, providers, users


def wrapped(fields: RequestFields, path: str) -> Section:
    result = settings_section(fields, path, write=Write(method="PATCH", path=path))
    result["envelope"] = "settings"
    return result


def backup(fields: RequestFields) -> Section:
    write = Write(
        method="PATCH", path="/api/backups/path", project={"path": "backupLocation"}
    )
    result = settings_section(fields, "/api/backups", write=write)
    options = properties(result["settings"])
    options["backupLocation"] = options.pop("path")
    return result


def authorized(fields: RequestFields, path: str) -> Section:
    server = settings_section(
        fields, "/api/authorize", write=Write(method="PATCH", path=path)
    )
    server["readMethod"] = "POST"
    server["envelope"] = "serverSettings"
    server["partial"] = True
    return server


def settings(fields: RequestFields) -> dict[str, Section]:
    email = wrapped(fields, "/api/emails/settings")
    email["partial"] = True
    properties(email["settings"]).pop("id")
    # An empty specific-user grant broadens access to every administrator.
    devices = properties(email["settings"])["ereaderDevices"]
    device = mapping(devices["items"])
    device["if"] = {"properties": {"availabilityOption": {"const": "specificUsers"}}}
    properties(device)["userNames"] = {
        "type": "array",
        "items": {"type": "string"},
        "minItems": 1,
    }
    device["then"] = {
        "oneOf": [{"required": ["users"]}, {"required": ["userNames"]}],
        "properties": {"users": {"minItems": 1}},
    }
    device["else"] = {"not": {"required": ["userNames"]}}

    # NotificationSettings resets omitted properties to defaults on PATCH.
    notifications = wrapped(fields, "/api/notifications")
    options = properties(notifications["settings"])
    notifications["write"]["project"] = {key: key for key in options}

    path = "/api/auth-settings"
    auth = settings_section(fields, path, write=Write(method="PATCH", path=path))
    auth["partial"] = True
    # A configured OIDC strategy keeps the issuer and credentials it loaded.
    auth["restart"] = True
    return {
        "email": email,
        "notifications": notifications,
        "server": authorized(fields, "/api/settings"),
        "sorting": authorized(fields, "/api/sorting-prefixes"),
        "backups": backup(fields),
        "authentication": auth,
    }


def extract(api: OpenAPI, release: str) -> dict[str, object]:
    fields = RequestFields(api)
    sections = settings(fields)
    resources = {
        "libraries": libraries(fields),
        "users": users(fields),
        "notifications": notifications(fields),
        "apiKeys": api_keys(fields),
        "metadataProviders": providers(fields),
        "collections": membership(fields, "collections"),
        "playlists": membership(fields, "playlists"),
    }
    resources["libraries"]["after"] = ["metadataProviders"]
    for resource in resources.values():
        allow_removal(
            resource, Removal(method="DELETE", path=resource["path"] + "/{id}")
        )
    resources["podcasts"] = podcasts(fields)
    resources["feeds"] = feeds(fields)
    identify(api, sections, resources)
    resources["shares"] = shares(fields)
    # Raw IDs and removal declarations carry no name references. Close links
    # and remove dependents before deleting the entities they refer to.
    resources["apiKeys"]["after"] = ["users"]
    resources["users"]["after"] = ["libraries"]
    resources["notifications"]["after"] = ["libraries"]
    resources["podcasts"]["after"] = ["libraries"]
    resources["collections"]["after"] = ["libraries"]
    resources["playlists"]["after"] = ["libraries", "podcasts"]
    resources["shares"]["after"] = ["libraries"]
    resources["feeds"]["after"] = ["collections", "libraries", "podcasts"]
    validate(
        api,
        sections,
        resources,
        handler_kinds=frozenset(
            {
                "libraries",
                "users",
                "notifications",
                "apiKeys",
                "providers",
                "podcasts",
                "membership",
            }
        ),
        custom_writes=frozenset({"feeds", "shares"}),
    )
    check_routes(api, sections, resources)
    return {"version": release, "sections": sections, "resources": resources}
