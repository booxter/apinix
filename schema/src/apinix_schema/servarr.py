from pathlib import Path
from typing import TypedDict

from openapi_pydantic.v3.v3_0 import OpenAPI

from .openapi import writable_fields


class Section(TypedDict):
    path: str
    settings: dict[str, object]


def specifications(source: Path, application: str) -> dict[int, Path]:
    """Find the API versions shipped in one application's source tree."""
    prefix = f"{application}.Api.V"
    versions = {}
    for path in source.glob(f"{prefix}*/openapi.json"):
        suffix = path.parent.name.removeprefix(prefix)
        if suffix.isdecimal():
            versions[int(suffix)] = path

    if not versions:
        raise ValueError(f"No versioned {application} OpenAPI documents in {source}")
    return versions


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
            fields = writable_fields(api, update.put)
        except (TypeError, ValueError) as error:
            raise ValueError(f"PUT {update_path}: {error}") from error

        # The ID comes from the live resource and selects the PUT target.
        fields.pop("id", None)
        if not fields:
            continue
        if name in sections:
            raise ValueError(
                f"Conflicting settings routes: {sections[name]['path']} and {path}"
            )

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
