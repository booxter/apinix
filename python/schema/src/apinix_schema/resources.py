import re
from typing import Unpack

from openapi_pydantic.v3.v3_0 import DataType, OpenAPI, Schema

from apinix_core.contract import IdentifierType, Write
from apinix_core.model import Collection, CollectionOptions, FieldSchema, Section

from .openapi import array_item, resolve, response_model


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


def identifier_type(api: OpenAPI, model: Schema, key: str) -> IdentifierType:
    field = resolve(api, (model.properties or {})[key])
    if field.type == DataType.INTEGER:
        return "integer"
    if field.type == DataType.STRING:
        return "string"
    raise ValueError(f"Unsupported identifier type for {key}: {field.type}")


def read_model(api: OpenAPI, path: str) -> Schema:
    operation = api.paths[path].get
    if not operation:
        raise ValueError(f"Missing GET {path}")
    return response_model(api, operation)


def identify(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    """Use the server's read model for IDs, including read-only fields."""
    for section in sections.values():
        parameter = re.search(r"\{(\w+)\}", section["write"]["path"])
        if parameter:
            model = read_model(api, section["path"])
            section["identifierType"] = identifier_type(api, model, parameter[1])

    for resource in resources.values():
        model = read_model(api, resource["path"])
        if "envelope" in resource:
            model = resolve(api, (model.properties or {})[resource["envelope"]])
        if "keyQuery" not in resource:
            model = array_item(api, model)
        key = resource.get("identifier", resource["identity"])
        if not isinstance(key, str):
            raise TypeError(f"{resource['path']}: missing identifier")
        resource["identifierType"] = identifier_type(api, model, key)
