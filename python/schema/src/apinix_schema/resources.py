import re
from typing import Unpack

from openapi_pydantic.v3.v3_0 import DataType, OpenAPI, Parameter, Schema

from apinix_core.contract import IdentifierType, Removal, Write
from apinix_core.model import Collection, CollectionOptions, FieldSchema, Section

from .fields import properties
from .openapi import RequestFields, array_item, resolve, response_model, write_operation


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
    component: str | None = None,
    exclude: tuple[str, ...] = (),
) -> Section:
    """Use the request contract unless the adapter supplies a verified model."""
    operation = write or Write(method="POST", path=path)
    model = fields.component(component) if component else fields.request(operation)
    model.pop("required", None)
    for name in exclude:
        properties(model).pop(name)
    for name in operation.get("omit", []):
        properties(model).pop(name, None)
    return section(path, model, operation)


def supplement(fields: RequestFields, target: Section, *names: str) -> None:
    """Fill explicitly selected open request fields from the read model."""
    path = target["path"]
    readable = properties(fields.field(response_fields(fields.api, target)))
    writable = properties(target["settings"])
    for key in names:
        if writable[key] not in ({}, {"type": "object", "additionalProperties": {}}):
            raise ValueError(f"{path}: {key} already has a request model")
        writable[key] = readable[key]
        writable[key].pop("required", None)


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
    result = Collection(
        path=path,
        identity=identity,
        pattern=pattern,
        settings=settings,
        create="insert" in options,
        update=write is not None
        or bool(options.get("parts") or options.get("children")),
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
    for param in (operation.parameters or []) + (route.parameters or []):
        if (
            isinstance(param, Parameter)
            and param.param_in == "path"
            and param.param_schema
        ):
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
        if resource.get("ordered"):
            array_item(api, model)
            continue
        if "keyQuery" not in resource:
            model = array_item(api, model)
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
