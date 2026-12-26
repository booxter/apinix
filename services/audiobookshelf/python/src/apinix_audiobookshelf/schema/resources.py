from apinix_core.contract import Write
from apinix_core.model import Collection, Reference
from apinix_schema.components import mapping
from apinix_schema.fields import add_references, object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection, paired_settings


def libraries(fields: RequestFields) -> Collection:
    path = "/api/libraries"
    insert = Write(method="POST", path=path)
    write = Write(method="PATCH", path=path + "/{id}")
    model = paired_settings(fields, insert, write, identity="name")
    options = properties(model)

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
    return collection(
        path,
        "name",
        model,
        identifier="id",
        kind="libraries",
        partial=True,
        insert=insert,
        write=write,
    )


def users(fields: RequestFields) -> Collection:
    path = "/api/users"
    insert = Write(method="POST", path=path)
    write = Write(method="PATCH", path=path + "/{id}")
    # Account activity belongs to the signed-in client.
    model = paired_settings(
        fields, insert, write, identity="username", exclude=("lastSeen",)
    )
    options = properties(model)
    options["passwordFile"]["createOnly"] = True
    options["providedByOpenID"] = {
        "type": "boolean",
        "description": "Wait for first OpenID login instead of creating a local user.",
    }
    model["if"] = {
        "required": ["providedByOpenID"],
        "properties": {"providedByOpenID": {"const": True}},
    }
    model["then"] = {
        "not": {"required": ["passwordFile"]},
        "properties": {
            "managePassword": {"const": False},
            "unlinkOpenID": {"const": False},
        },
    }
    options["managePassword"] = {
        "type": "boolean",
        "description": "Apply changes to passwordFile to an existing account.",
    }
    options["unlinkOpenID"] = {
        "type": "boolean",
        "description": "Keep this account detached from its OpenID identity.",
    }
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
        references=links,
        partial=True,
        kind="users",
        insert=insert,
        write=write,
    )


def notifications(fields: RequestFields) -> Collection:
    path = "/api/notifications"
    insert = Write(method="POST", path=path)
    write = Write(method="PATCH", path=path + "/{id}")
    model = paired_settings(fields, insert, write)
    properties(model)["urlsFile"]["description"] = (
        "Absolute path to a JSON array of private Apprise URLs."
    )
    # NotificationSettings.updateNotification reads the ID from the body too.
    return collection(
        path,
        ["eventName", "libraryId"],
        model,
        identifier="id",
        envelope="settings.notifications",
        optionalIdentity=["libraryId"],
        kind="notifications",
        insert=insert,
        write=write,
    )


def providers(fields: RequestFields) -> Collection:
    path = "/api/custom-metadata-providers"
    model = fields.posted(path)
    properties(model).pop("name")
    model["onCreate"] = {"required": fields.creation_fields(path, "name")}
    properties(model)["replace"] = {
        "type": "boolean",
        "description": "Allow replacement of an unused provider.",
    }
    return collection(
        path,
        "name",
        model,
        identifier="id",
        kind="providers",
        insert=Write(method="POST", path=path),
        write=Write(method="POST", path=path),
    )


def api_keys(fields: RequestFields) -> Collection:
    path = "/api/api-keys"
    insert = Write(method="POST", path=path)
    write = Write(method="PATCH", path=path + "/{id}")
    model = paired_settings(fields, insert, write, identity="name")
    options = properties(model)
    options["issue"] = {
        "type": "boolean",
        "description": "Issue a key and save its token in private Apinix state.",
    }
    # Require an explicit activation choice when issuing a key.
    required = mapping(model["onCreate"])["required"]
    if isinstance(required, list) and "isActive" not in required:
        required.append("isActive")
    links = {"userName": Reference(resource="users", field="userId", many=False)}
    add_references(properties(model), links)
    return collection(
        path,
        "name",
        model,
        identifier="id",
        kind="apiKeys",
        insert=insert,
        references=links,
        partial=True,
        write=write,
    )
