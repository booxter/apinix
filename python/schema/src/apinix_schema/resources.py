import re
from typing import Unpack

from openapi_pydantic.v3.v3_0 import DataType, OpenAPI, Schema

from apinix_core.contract import IdentifierType, Removal, Write
from apinix_core.model import Collection, CollectionOptions, FieldSchema, Section
from apinix_core.validation import capabilities

from .fields import object_schema, properties
from .openapi import (
    RequestFields,
    array_item,
    parameters,
    resolve,
    response_model,
    write_operation,
)


def section(
    path: str,
    settings: FieldSchema,
    write: Write,
    *,
    lists: dict[str, str] | None = None,
) -> Section:
    result = Section(path=path, settings=settings, write=write)
    if lists:
        result["lists"] = lists
    return result


def settings_section(
    fields: RequestFields,
    path: str,
    *,
    write: Write | None = None,
    exclude: tuple[str, ...] = (),
) -> Section:
    """Project settings from the request contract."""
    operation = write or Write(method="POST", path=path)
    model = fields.request(operation)
    model.pop("required", None)
    for name in exclude:
        properties(model).pop(name)
    for name in operation.get("omit", []):
        properties(model).pop(name, None)
    return section(path, model, operation)


def paired_settings(
    fields: RequestFields,
    insert: Write,
    write: Write,
    *,
    identity: str | None = None,
    exclude: tuple[str, ...] = (),
) -> FieldSchema:
    """Combine two object writes and limit the insert to supported wire keys."""
    create = fields.request(insert)
    initial = properties(create)
    options = properties(fields.request(write))
    keys = create.get("required", [])
    if not isinstance(keys, list):
        raise TypeError("Invalid creation requirements")
    required = [key for key in keys if key != identity]
    for key in exclude:
        if key in required:
            raise ValueError(f"Cannot exclude required input {key}")
        initial.pop(key, None)
        options.pop(key, None)

    omitted = sorted(
        str(field.get("secretFor", key))
        for key, field in options.items()
        if key not in initial
    )
    if omitted:
        insert["omit"] = omitted
    for key in initial.keys() - options.keys():
        options[key] = initial[key] | {"createOnly": True}
    if identity:
        options.pop(identity)
    return object_schema(
        options, on_create={"required": required} if required else None
    )


def collection(
    path: str,
    identity: str | list[str],
    settings: FieldSchema,
    *,
    pattern: str = ".+",
    write: Write | None = None,
    **options: Unpack[CollectionOptions],
) -> Collection:
    """Derive capabilities from operations."""
    create, update = capabilities(options, write)
    result = Collection(
        path=path,
        identity=identity,
        pattern=pattern,
        settings=settings,
        create=create,
        update=update,
        **options,
    )
    if write is not None:
        result["write"] = write
    return result


def allow_removal(resource: Collection, operation: Removal) -> None:
    fields = properties(resource["settings"])
    if "absent" in fields:
        raise ValueError("Resource already defines absent")
    fields["absent"] = {
        "type": "boolean",
        "description": "Remove this entry. Omitted entries are preserved.",
    }
    resource["remove"] = operation


def path_type(api: OpenAPI, write: Write | None) -> DataType | None:
    if not write or "{" not in write["path"]:
        return None
    route = api.paths[write["path"]]
    operation = write_operation(route, write)
    for param in parameters(api, route, operation).values():
        if param.param_in == "path" and param.param_schema:
            return resolve(api, param.param_schema).type
    return None


def identifier_type(
    api: OpenAPI, model: Schema, key: str, write: Write | None
) -> IdentifierType:
    field = resolve(api, (model.properties or {})[key])
    target = path_type(api, write)
    # A string path accepts serialized integers, but an integer slot
    # cannot safely accept arbitrary strings or fractional numbers.
    if target == DataType.INTEGER and field.type == DataType.STRING:
        raise ValueError(f"String identifier {key} cannot bind an integer parameter")
    if field.type == DataType.INTEGER or (
        # Numeric routes can bind the runtime's checked integer IDs. A
        # fractional value still fails checked_identifier before a write.
        field.type == DataType.NUMBER
        and target in (DataType.INTEGER, DataType.NUMBER, DataType.STRING)
    ):
        return "integer"
    if field.type == DataType.STRING:
        return "string"
    raise ValueError(f"Unsupported identifier type for {key}: {field.type}")


def read_model(api: OpenAPI, path: str) -> Schema:
    operation = api.paths[path].get
    if not operation:
        raise ValueError(f"Missing GET {path}")
    return response_model(api, operation)


def response_fields(api: OpenAPI, definition: Section) -> Schema:
    path = definition["path"]
    if definition.get("readMethod") == "POST":
        operation = api.paths[path].post
        if not operation:
            raise ValueError(f"Missing POST {path}")
        model = response_model(api, operation)
    else:
        model = read_model(api, path)
    if "envelope" in definition:
        for key in definition["envelope"].split("."):
            model = resolve(api, (model.properties or {})[key])
    return model


def collection_item(api: OpenAPI, model: Schema) -> tuple[str | None, Schema]:
    """Only unwrap a response when a single array identifies its records."""
    if model.type == DataType.ARRAY:
        return None, array_item(api, model)
    arrays = {
        name: field
        for name, definition in (model.properties or {}).items()
        if (field := resolve(api, definition)).type == DataType.ARRAY
    }
    if not arrays:
        raise ValueError("Expected an array of resources or a collection envelope")
    if len(arrays) > 1:
        raise ValueError(f"Select a collection envelope explicitly: {sorted(arrays)}")
    name, array = arrays.popitem()
    return name, array_item(api, array)


def identify(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    """Use the server's read model for IDs, including read-only fields."""
    for section in sections.values():
        parameter = re.search(r"\{(\w+)\}", section["write"]["path"])
        if parameter:
            model = response_fields(api, section)
            section["identifierType"] = identifier_type(
                api, model, parameter[1], section["write"]
            )

    for resource in resources.values():
        model = response_fields(api, resource)
        if "keyQuery" not in resource:
            envelope, model = collection_item(api, model)
            if envelope:
                resource["envelope"] = envelope
        if resource.get("ordered"):
            continue
        if (
            not resource["update"]
            and isinstance(resource["identity"], list)
            and "identifier" not in resource
        ):
            # Presence-only resources are matched by value and never bind an ID.
            continue
        key = resource.get("identifier", resource["identity"])
        if not isinstance(key, str):
            raise TypeError(f"{resource['path']}: missing identifier")
        resource["identifierType"] = identifier_type(
            api, model, key, resource.get("write")
        )
