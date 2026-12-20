from typing import Unpack

from apinix_core.contract import Write

from .fields import Fields, object_schema
from .model import Collection, CollectionOptions, FieldSchema, Section


def section(path: str, settings: FieldSchema, write: Write) -> Section:
    return {"path": path, "settings": settings, "write": write}


def collection(
    path: str,
    identity: str | list[str],
    fields: Fields,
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
        settings=object_schema(fields),
        create="insert" in options,
        update=write is not None
        or bool(options.get("parts") or options.get("children")),
        **options,
    )
    if write is not None:
        result["write"] = write
    return result
