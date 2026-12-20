import json
import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from .reconcile import Settings


@dataclass(frozen=True)
class Section:
    name: str
    path: str
    desired: Settings


@dataclass(frozen=True)
class Collection:
    name: str
    path: str
    identity: str
    entries: dict[str, Settings]
    create: bool
    update: bool


@dataclass(frozen=True)
class Manifest:
    sections: list[Section]
    collections: list[Collection]


def mapping(value: object, name: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"{name}: expected an object")
    return value


def api_path(definition: Settings, name: str) -> str:
    path = definition.get("path")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError(f"{name}: expected an API path relative to the endpoint")
    return path


def validate(settings: object, desired: object, name: str) -> Settings:
    validator = Draft7Validator(mapping(settings, name))
    if not isinstance(desired, dict) or not validator.is_valid(desired):
        raise ValueError(f"{name}: manifest does not match the settings schema")
    return desired


def load_manifest(schema: Path, manifest: Path) -> Manifest:
    """Validate the entire declaration before allowing any writes."""
    model = mapping(json.loads(schema.read_bytes()), "schema")
    declared = mapping(json.loads(manifest.read_bytes()), "manifest")
    if declared.keys() - {"settings", "resources"}:
        raise ValueError("Expected settings and resources in manifest")

    sections = []
    definitions = mapping(model.get("sections"), "sections")
    for name, value in mapping(declared.get("settings", {}), "settings").items():
        definition = mapping(definitions.get(name), name)
        desired = validate(definition.get("settings"), value, name)
        if desired:
            sections.append(Section(name, api_path(definition, name), desired))

    collections = []
    resources = mapping(model.get("resources", {}), "resources")
    for name, value in mapping(declared.get("resources", {}), "resources").items():
        definition = mapping(resources.get(name), name)
        identity = definition.get("identity")
        pattern = definition.get("pattern")
        if not isinstance(identity, str) or not isinstance(pattern, str):
            raise TypeError(f"{name}: missing collection identity or pattern")

        entries = {}
        for key, fields in mapping(value, name).items():
            if not re.fullmatch(pattern, key):
                raise ValueError(f"{name}: invalid {identity} {key!r}")
            entries[key] = validate(definition.get("settings"), fields, f"{name}.{key}")

        if entries:
            collections.append(
                Collection(
                    name,
                    api_path(definition, name),
                    identity,
                    entries,
                    definition.get("create") is True,
                    definition.get("update") is True,
                )
            )

    return Manifest(sections, collections)
