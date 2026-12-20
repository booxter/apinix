from apinix_core.contract import Write
from apinix_schema.fields import object_schema, properties, reference_field, secret
from apinix_schema.model import Collection, FieldSchema, Reference
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection


def libraries(fields: RequestFields) -> Collection:
    path = "/Library/VirtualFolders"
    options = properties(fields.posted(path))["LibraryOptions"]
    result = collection(
        path,
        "Name",
        {
            "collectionType": fields.component("CollectionTypeOptions")
            | {"wire": "CollectionType", "immutable": True},
            "libraryOptions": options
            | {"wire": "LibraryOptions", "lists": {"TypeOptions": "Type"}},
        },
        identifier="ItemId",
        insert={
            "method": "POST",
            "path": path,
            "query": {"name": "Name", "collectionType": "CollectionType"},
            "constants": {"refreshLibrary": "true"},
            "project": {"LibraryOptions": "LibraryOptions"},
        },
        write={
            "method": "POST",
            "path": path + "/LibraryOptions",
            "project": {"Id": "ItemId", "LibraryOptions": "LibraryOptions"},
        },
    )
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


def display_preferences(fields: RequestFields, path: str) -> FieldSchema:
    preferences = fields.posted(path)
    for key in ("Client", "Id"):
        properties(preferences).pop(key)
    return {
        "type": "object",
        "description": "Display preferences keyed by client and then view ID.",
        "additionalProperties": {
            "type": "object",
            "propertyNames": {"pattern": "^[^/]+$", "not": {"enum": [".", ".."]}},
            "additionalProperties": preferences,
        },
    }


def users(fields: RequestFields) -> Collection:
    policy = "/Users/{userId}/Policy"
    config = "/Users/Configuration"
    display = "/DisplayPreferences/{displayPreferencesId}"
    settings = {
        "policy": fields.posted(policy) | {"wire": "Policy"},
        "configuration": fields.posted(config) | {"wire": "Configuration"},
        "displayPreferences": display_preferences(fields, display),
        "passwordFile": secret(
            "Password",
            "Absolute path to the initial password. "
            "Only used when creating an account.",
        )
        | {"createOnly": True},
    }
    links = {
        "policy.enabledFolderNames": Reference(
            resource="libraries", field="EnabledFolders", many=True
        ),
        "configuration.orderedViewNames": Reference(
            resource="libraries", field="OrderedViews", many=True
        ),
    }
    for alias, link in links.items():
        group, name = alias.split(".")
        properties(settings[group])[name] = reference_field(link) | {
            "description": f"Select {link['field']} by library name.",
        }

    result = collection(
        "/Users",
        "Name",
        settings,
        identifier="Id",
        references=links,
        insert={
            "method": "POST",
            "path": "/Users/New",
            "project": {"Name": "Name", "Password": "Password"},
        },
        parts={
            "Policy": {"method": "POST", "path": policy, "body": "Policy"},
            "Configuration": {
                "method": "POST",
                "path": config,
                "query": {"userId": "Id"},
                "body": "Configuration",
            },
        },
        children={
            "displayPreferences": {
                "path": display,
                "method": "POST",
                "parentQuery": "userId",
                "groupQuery": "client",
            }
        },
    )
    result["settings"]["onCreate"] = {"required": ["passwordFile"]}
    return result


def scheduled_tasks(fields: RequestFields) -> Collection:
    path = "/ScheduledTasks/{taskId}/Triggers"
    triggers = fields.posted(path)
    item = triggers["items"]
    if not isinstance(item, dict):
        raise TypeError("Expected scheduled task triggers")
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
    return collection(
        "/ScheduledTasks",
        "Key",
        {"triggers": triggers | {"wire": "Triggers"}},
        identifier="Id",
        write={"method": "POST", "path": path, "body": "Triggers"},
    )


def devices(fields: RequestFields) -> Collection:
    path = "/Devices/Options"
    name = properties(fields.posted(path))["CustomName"]
    save = Write(method="POST", path=path, query={"id": "DeviceId"})
    result = collection(
        path,
        "DeviceId",
        {"CustomName": name | {"minLength": 1}},
        keyQuery="id",
        insert=save,
        write=save,
    )
    result["settings"]["required"] = ["CustomName"]
    return result


def api_keys() -> Collection:
    path = "/Auth/Keys"
    return collection(
        path,
        "AppName",
        {},
        envelope="Items",
        identityOnly=True,
        insert={
            "method": "POST",
            "path": path,
            "query": {"app": "AppName"},
            "project": {},
        },
    )


def plugins() -> Collection:
    # Installation and activation use commands instead of ordinary row writes.
    return Collection(
        path="/Plugins",
        identity="Id",
        pattern="[0-9a-f]{32}",
        kind="plugins",
        create=True,
        update=True,
        settings=object_schema(
            {
                "name": {
                    "type": "string",
                    "description": "Package name for installation.",
                },
                "enabled": {"type": "boolean"},
                "configurationFile": secret(
                    "configuration",
                    "Absolute path to a JSON file containing "
                    "the plugin settings to manage.",
                ),
            }
        ),
    )


def resources(fields: RequestFields) -> dict[str, Collection]:
    return {
        "libraries": libraries(fields),
        "users": users(fields),
        "scheduledTasks": scheduled_tasks(fields),
        "devices": devices(fields),
        "apiKeys": api_keys(),
        "plugins": plugins(),
    }
