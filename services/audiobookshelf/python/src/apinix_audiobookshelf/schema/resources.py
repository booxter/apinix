from apinix_core.contract import Write
from apinix_core.model import Collection, Reference
from apinix_schema.components import mapping
from apinix_schema.fields import add_references, object_schema, properties
from apinix_schema.openapi import RequestFields, protect
from apinix_schema.resources import collection


def libraries(fields: RequestFields) -> Collection:
    path = "/api/libraries"
    write = Write(method="PATCH", path=path + "/{id}")
    model = fields.request(write)
    options = properties(model)
    options.pop("name")
    model.pop("required", None)

    # IDs for existing folders come from the server.
    folders = options["folders"]
    path_field = properties(mapping(folders["items"]))["fullPath"]
    folders.update(
        {
            "items": object_schema({"fullPath": path_field}, required=["fullPath"]),
            "minItems": 1,
        }
    )
    options["removeFolders"] = {
        "type": "array",
        "items": path_field,
        "description": "Explicitly remove these folders and their indexed items.",
    }
    options["mediaType"]["immutable"] = True
    model["onCreate"] = {"required": ["folders"]}
    return collection(
        path,
        "name",
        model,
        identifier="id",
        envelope="libraries",
        kind="libraries",
        partial=True,
        insert=Write(method="POST", path=path, omit=["displayOrder"]),
        write=write,
    )


def users(fields: RequestFields) -> Collection:
    path = "/api/users"
    write = Write(method="PATCH", path=path + "/{id}")
    model = fields.request(write)
    options = properties(model)
    options.pop("username")
    options.pop("lastSeen", None)
    protect(model, "password")
    options["passwordFile"]["createOnly"] = True
    options["managePassword"] = {
        "type": "boolean",
        "description": "Apply changes to passwordFile to an existing account.",
    }
    options["unlinkOpenID"] = {
        "type": "boolean",
        "description": "Keep this account detached from its OpenID identity.",
    }
    model["onCreate"] = {"required": ["passwordFile"]}
    links = {
        "libraryNames": Reference(
            resource="libraries", field="librariesAccessible", many=True
        )
    }
    add_references(options, links)
    return collection(
        path,
        "username",
        model,
        identifier="id",
        envelope="users",
        references=links,
        partial=True,
        kind="users",
        insert=Write(method="POST", path=path),
        write=write,
    )


def notifications(fields: RequestFields) -> Collection:
    path = "/api/notifications"
    write = Write(method="PATCH", path=path + "/{id}")
    model = fields.request(write)
    required = fields.request_model(Write(method="POST", path=path)).required or []
    protect(model, "urls")
    properties(model)["urlsFile"]["description"] = (
        "Absolute path to a JSON array of private Apprise URLs."
    )
    model["onCreate"] = {
        "required": ["urlsFile" if key == "urls" else key for key in required]
    }
    # NotificationSettings.updateNotification reads the ID from the body too.
    return collection(
        path,
        ["eventName", "libraryId"],
        model,
        identifier="id",
        envelope="settings.notifications",
        optionalIdentity=["libraryId"],
        kind="notifications",
        insert=Write(method="POST", path=path),
        write=write,
    )


def providers(fields: RequestFields) -> Collection:
    path = "/api/custom-metadata-providers"
    model = fields.posted(path)
    properties(model).pop("name")
    protect(model, "authHeaderValue")
    model["onCreate"] = {"required": ["url", "mediaType"]}
    properties(model)["replace"] = {
        "type": "boolean",
        "description": "Allow replacement of an unused provider.",
    }
    return collection(
        path,
        "name",
        model,
        identifier="id",
        envelope="providers",
        kind="providers",
        insert=Write(method="POST", path=path),
        write=Write(method="POST", path=path),
    )


def api_keys(fields: RequestFields) -> Collection:
    path = "/api/api-keys"
    write = Write(method="PATCH", path=path + "/{id}")
    model = fields.request(write)
    options = properties(model)
    options["expiresIn"] = properties(fields.posted(path))["expiresIn"]
    options["expiresIn"]["createOnly"] = True
    options["issue"] = {
        "type": "boolean",
        "description": "Issue a key and save its token in private Apinix state.",
    }
    model["onCreate"] = {"required": ["userId", "isActive"]}
    links = {"userName": Reference(resource="users", field="userId", many=False)}
    add_references(properties(model), links)
    return collection(
        path,
        "name",
        model,
        identifier="id",
        envelope="apiKeys",
        kind="apiKeys",
        insert=Write(method="POST", path=path),
        references=links,
        partial=True,
        write=write,
    )
