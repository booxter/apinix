"""Translate Hono settings and managed collections."""

from apinix_core.contract import Write
from apinix_core.model import Collection, Section
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import (
    collection,
    read_model,
    section,
    settings_section,
)

from .plugins import plugins


def server(fields: RequestFields) -> Section:
    result = settings_section(fields, "/settings")
    result["partial"] = True
    # The handler defaults omitted inbox flags and replaces permission maps.
    options = properties(result["settings"])
    replace = ["inbox"]
    if "defaultPermissions" in properties(options["security"]):
        replace.append("security.defaultPermissions")
    result["replaceFields"] = [
        *replace,
        "integrations.prowlarr.indexers",
        "integrations.news.groups",
    ]
    # Rotating the server's own key requires a separate handoff.
    properties(options["integrations"]).pop("general")
    return result


def worker_settings(fields: RequestFields, write: Write) -> Section:
    # The request accepts strings as well as numbers for concurrency.
    # Use the representation returned by the server for stable comparisons.
    path = write["path"]
    readable = properties(fields.field(read_model(fields.api, path)))
    keys = fields.request_model(write).properties or {}
    model = object_schema({key: readable[key] for key in keys})
    return section(path, model, write)


def users(fields: RequestFields, insert: Write, update: Write) -> Collection:
    model = fields.request(update)
    options = properties(model)
    options.pop("currentPasswordFile")
    options["passwordFile"] = properties(fields.posted("/users"))["passwordFile"]
    options["passwordFile"]["createOnly"] = True
    model["onCreate"] = {"required": ["passwordFile"]}
    return collection(
        "/users",
        "username",
        model,
        identifier="id",
        partial=True,
        insert=insert,
        write=update,
    )


def configuration(
    fields: RequestFields,
) -> tuple[dict[str, Section], dict[str, Collection]]:
    sections = {"server": server(fields)}
    resources: dict[str, Collection] = {}
    worker = Write(method="PUT", path="/playlists/worker/settings")
    if fields.supports(worker["path"], worker):
        sections["playlistWorker"] = worker_settings(fields, worker)
        sections["playlistWorker"]["partial"] = True

    plugin = Write(method="PUT", path="/plugins/{id}")
    if fields.supports("/plugins", plugin):
        resources["plugins"] = plugins(fields, plugin)

    insert = Write(method="POST", path="/users", omit=["status"])
    update = Write(method="PATCH", path="/users/{id}")
    if fields.supports("/users", insert, update):
        resources["users"] = users(fields, insert, update)

    folders = "/library/files/read-only-folders"
    add = Write(method="POST", path=folders)
    if fields.supports(folders, add):
        resources["libraryFolders"] = collection(
            folders,
            "path",
            object_schema({}),
            envelope="folders",
            identityOnly=True,
            insert=add,
        )
    return sections, resources
