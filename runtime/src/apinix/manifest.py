import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from .reconcile import Settings


@dataclass(frozen=True)
class Section:
    name: str
    path: str
    desired: Settings


def load_sections(schema: Path, manifest: Path) -> list[Section]:
    """Validate the entire declaration before allowing any writes."""
    model = json.loads(schema.read_bytes())
    if not isinstance(model, dict) or not isinstance(model.get("sections"), dict):
        raise TypeError("Missing settings sections in schema")

    declared = json.loads(manifest.read_bytes())
    if not isinstance(declared, dict):
        raise TypeError("Expected an object of settings sections")

    sections = []
    for name, desired in declared.items():
        definition = model["sections"].get(name)
        if not isinstance(definition, dict):
            raise TypeError(f"Unknown settings section: {name}")

        path = definition.get("path")
        if (
            not isinstance(path, str)
            or not path.startswith("/")
            or path.startswith("//")
        ):
            raise ValueError(f"{name}: expected an API path relative to the endpoint")

        settings = definition.get("settings")
        if not isinstance(settings, dict):
            raise TypeError(f"{name}: missing settings schema")
        validator = Draft7Validator(settings)
        if not isinstance(desired, dict) or not validator.is_valid(desired):
            raise ValueError(f"{name}: manifest does not match the settings schema")

        if desired:
            sections.append(Section(name, path, desired))

    return sections
