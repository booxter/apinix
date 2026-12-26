from dataclasses import dataclass

from openapi_pydantic.v3.v3_0 import OpenAPI, Operation, Schema

from apinix_core.model import Section
from apinix_schema.fields import Fields, object_schema
from apinix_schema.openapi import response_model, writable_fields
from apinix_schema.resources import collection_item, section


@dataclass(frozen=True)
class CollectionRoute:
    model: Schema
    write: Operation
    create: bool
    update: bool
    paged: bool


def writable_collections(api: OpenAPI, version: int) -> set[str]:
    """Servarr lists collections at the API root and updates individual IDs."""
    prefix = f"/api/v{version}/"
    names = set()
    for path, route in api.paths.items():
        name = path.removeprefix(prefix)
        if not name or "/" in name or not route.get:
            continue
        item = api.paths.get(path + "/{id}")
        if (
            route.post
            or route.put
            or route.patch
            or (item and (item.put or item.patch))
        ):
            names.add(name)
    return names


def collection_route(api: OpenAPI, path: str) -> CollectionRoute | None:
    route = api.paths.get(path)
    if not route:
        return None

    item = api.paths.get(path + "/{id}")
    update = item.put if item else None
    write = route.post or update
    if not route.get or not write:
        raise ValueError(f"{path}: expected a list and a write operation")

    model = response_model(api, route.get)
    properties = model.properties or {}
    _, record = collection_item(api, model)
    paged = {"page", "totalRecords"} <= properties.keys()

    return CollectionRoute(
        model=record,
        write=write,
        create=route.post is not None,
        update=update is not None,
        paged=paged,
    )


def settings_fields(api: OpenAPI, name: str, update: Operation) -> Fields:
    fields = writable_fields(api, update)
    # The ID comes from the live resource and selects the PUT target.
    fields.pop("id", None)
    if name == "importlist" and "listSyncTag" in fields:
        fields["listSyncTag"].update(
            reference="tag",
            description="Tag label for keepAndTag. Zero clears it in other modes.",
        )
    return fields


def discover(api: OpenAPI, version: int) -> dict[str, Section]:
    prefix = f"/api/v{version}/"
    sections: dict[str, Section] = {}
    for path, route in api.paths.items():
        if not path.startswith(prefix) or not route.get:
            continue

        group, _, name = path.removeprefix(prefix).partition("/")
        if group not in {"config", "settings"} or not name or "/" in name:
            continue
        # Both names cover credentials and settings that can sever our connection.
        if name in {"host", "general"}:
            continue

        update_path = path + "/{id}"
        update = api.paths.get(update_path)
        if not update or not update.put:
            continue

        try:
            fields = settings_fields(api, name, update.put)
        except (TypeError, ValueError) as error:
            raise ValueError(f"PUT {update_path}: {error}") from error

        if not fields:
            continue
        if name in sections:
            raise ValueError(
                f"Conflicting settings routes: {sections[name]['path']} and {path}"
            )

        sections[name] = section(
            path, object_schema(fields), {"method": "PUT", "path": update_path}
        )

    if not sections:
        raise ValueError(f"No writable settings found under {prefix}")
    return sections
