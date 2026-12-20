import json
import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from .reconcile import Settings
from .records import mapping


@dataclass(frozen=True)
class Section:
    name: str
    path: str
    desired: Settings


@dataclass(frozen=True)
class Reference:
    resource: str
    field: str
    many: bool


@dataclass(frozen=True)
class Collection:
    name: str
    path: str
    identity: str | list[str]
    entries: dict[str, Settings]
    create: bool
    update: bool
    template: str | None
    references: dict[str, Reference]
    requires: dict[str, str]
    after: set[str]
    kind: str | None

    @property
    def dependencies(self) -> set[str]:
        fields = {key for entry in self.entries.values() for key in entry}
        targets = {
            ref.resource for key, ref in self.references.items() if key in fields
        }
        return targets | {self.requires[key] for key in fields & self.requires.keys()}


@dataclass(frozen=True)
class Manifest:
    sections: list[Section]
    collections: list[Collection]


def api_path(definition: Settings, name: str, key: str = "path") -> str:
    path = definition.get(key)
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError(f"{name}: expected an API path relative to the endpoint")
    return path


def validate(settings: object, desired: object, name: str) -> Settings:
    validator = Draft7Validator(mapping(settings, name))
    if not isinstance(desired, dict) or not validator.is_valid(desired):
        raise ValueError(f"{name}: manifest does not match the settings schema")
    return desired


def load_reference(value: object) -> Reference:
    definition = mapping(value, "reference")
    resource = definition.get("resource")
    field = definition.get("field")
    many = definition.get("many")
    if (
        not isinstance(resource, str)
        or not isinstance(field, str)
        or not isinstance(many, bool)
    ):
        raise TypeError("Expected a reference with resource, field and cardinality")
    return Reference(resource, field, many)


def load_collection(name: str, definition: Settings, value: object) -> Collection:
    identity = definition.get("identity")
    pattern = definition.get("pattern")
    if isinstance(identity, list):
        if not identity or not all(isinstance(field, str) for field in identity):
            raise TypeError(f"{name}: invalid identity fields")
    elif not isinstance(identity, str):
        raise TypeError(f"{name}: missing collection identity")
    if not isinstance(pattern, str):
        raise TypeError(f"{name}: missing collection identity or pattern")

    entries = {}
    for key, fields in mapping(value, name).items():
        if not re.fullmatch(pattern, key):
            raise ValueError(f"{name}: invalid {identity} {key!r}")
        entries[key] = validate(definition.get("settings"), fields, f"{name}.{key}")

    references = {
        key: load_reference(value)
        for key, value in mapping(definition.get("references", {}), name).items()
    }
    requires = {}
    for field, target in mapping(definition.get("requires", {}), name).items():
        if not isinstance(target, str):
            raise TypeError(f"{name}: invalid dependency for {field}")
        requires[field] = target

    after = definition.get("after", [])
    kind = definition.get("kind")
    if not isinstance(after, list) or not all(isinstance(item, str) for item in after):
        raise TypeError(f"{name}: invalid ordering dependencies")
    if kind is not None and not isinstance(kind, str):
        raise TypeError(f"{name}: invalid collection kind")

    return Collection(
        name=name,
        path=api_path(definition, name),
        identity=identity,
        entries=entries,
        create=definition.get("create") is True,
        update=definition.get("update") is True,
        template=api_path(definition, name, "template")
        if "template" in definition
        else None,
        references=references,
        requires=requires,
        after=set(after),
        kind=kind,
    )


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

    resources = mapping(model.get("resources", {}), "resources")
    collections = {}
    dependencies = set()
    for name, value in mapping(declared.get("resources", {}), "resources").items():
        collection = load_collection(name, mapping(resources.get(name), name), value)
        if collection.entries:
            collections[name] = collection
            dependencies.update(collection.dependencies)

    # References may select an existing resource we don't manage.
    for target in sorted(dependencies - collections.keys()):
        collections[target] = load_collection(
            target, mapping(resources.get(target), target), {}
        )
    return Manifest(sections, list(collections.values()))
