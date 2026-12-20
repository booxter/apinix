from apinix_core.contract import Write
from apinix_schema.fields import add_references, object_schema, properties, secret
from apinix_schema.model import Collection, FieldSchema, Reference
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection


def libraries(fields: RequestFields) -> Collection:
    path = "/Library/VirtualFolders"
    options = properties(fields.posted(path))["LibraryOptions"]
    on_create: FieldSchema = {
        "required": ["collectionType", "libraryOptions"],
        "properties": {
            "libraryOptions": {
                "required": ["PathInfos"],
                "properties": {"PathInfos": {"minItems": 1}},
            }
        },
    }
    return collection(
        path,
        "Name",
        object_schema(
            {
                "collectionType": fields.component("CollectionTypeOptions")
                | {"wire": "CollectionType", "immutable": True},
                "libraryOptions": options
                | {"wire": "LibraryOptions", "lists": {"TypeOptions": "Type"}},
            },
            on_create=on_create,
        ),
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


def display_preferences(fields: RequestFields, path: str) -> FieldSchema:
    preferences = fields.posted(path)
    editable = {
        name: field
        for name, field in properties(preferences).items()
        if name not in {"Client", "Id"}
    }
    return {
        "type": "object",
        "description": "Display preferences keyed by client and then view ID.",
        "additionalProperties": {
            "type": "object",
            "propertyNames": {"pattern": "^[^/]+$", "not": {"enum": [".", ".."]}},
            "additionalProperties": preferences | {"properties": editable},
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
    add_references(
        settings,
        links,
        descriptions={
            alias: f"Select {link['field']} by library name."
            for alias, link in links.items()
        },
    )

    return collection(
        "/Users",
        "Name",
        object_schema(settings, on_create={"required": ["passwordFile"]}),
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


def scheduled_tasks(fields: RequestFields) -> Collection:
    path = "/ScheduledTasks/{taskId}/Triggers"
    triggers = fields.posted(path)
    item = triggers["items"]
    if not isinstance(item, dict):
        raise TypeError("Expected scheduled task triggers")
    conditions = [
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
    trigger = item | {"required": ["Type"], "allOf": conditions}
    settings = {"triggers": triggers | {"wire": "Triggers", "items": trigger}}
    return collection(
        "/ScheduledTasks",
        "Key",
        object_schema(settings),
        identifier="Id",
        write={"method": "POST", "path": path, "body": "Triggers"},
    )


def devices(fields: RequestFields) -> Collection:
    path = "/Devices/Options"
    name = properties(fields.posted(path))["CustomName"]
    save = Write(method="POST", path=path, query={"id": "DeviceId"})
    return collection(
        path,
        "DeviceId",
        object_schema({"CustomName": name | {"minLength": 1}}, required=["CustomName"]),
        keyQuery="id",
        insert=save,
        write=save,
    )


def api_keys() -> Collection:
    path = "/Auth/Keys"
    return collection(
        path,
        "AppName",
        object_schema({}),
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
