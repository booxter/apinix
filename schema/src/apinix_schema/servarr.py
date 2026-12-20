from typing import TypedDict

from openapi_pydantic.v3.v3_0 import OpenAPI

from .openapi import writable_fields


class Section(TypedDict):
    path: str
    settings: dict[str, object]


def discover(api: OpenAPI, version: int) -> dict[str, Section]:
    prefix = f"/api/v{version}/config/"
    sections: dict[str, Section] = {}
    for path, route in api.paths.items():
        if not path.startswith(prefix) or not route.get:
            continue

        name = path.removeprefix(prefix)
        # Host settings include credentials and can change our connection.
        if not name or "/" in name or name == "host":
            continue

        update_path = path + "/{id}"
        update = api.paths.get(update_path)
        if not update or not update.put:
            continue

        try:
            fields = writable_fields(api, update.put)
        except (TypeError, ValueError) as error:
            raise ValueError(f"PUT {update_path}: {error}") from error

        # The ID comes from the live resource and selects the PUT target.
        fields.pop("id", None)
        if fields:
            sections[name] = {
                "path": path,
                "settings": {
                    "type": "object",
                    "properties": fields,
                    "additionalProperties": False,
                },
            }

    if not sections:
        raise ValueError(f"No writable settings found under {prefix}")
    return sections
