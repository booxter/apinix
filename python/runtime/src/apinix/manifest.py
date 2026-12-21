import json
import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from apinix_core import validation
from apinix_core.contract import Child, IdentifierType, Pagination, Removal, Variant
from apinix_core.model import Collection as CollectionSpec
from apinix_core.model import Reference

from .credentials import resolve_secrets
from .declaration import read_config
from .json_schema import entry_schema
from .operations import Write
from .reconcile import Settings
from .records import mapping, rows


@dataclass(frozen=True)
class Section:
    name: str
    path: str
    desired: Settings
    write: Write
    lists: dict[str, str]
    identifier_type: IdentifierType | None = None
    partial: bool = False
    replace_fields: frozenset[str] = frozenset()
    restart: bool = False
    read_method: str = "GET"
    envelope: str | None = None


@dataclass(frozen=True)
class FieldReference:
    parents: tuple[str, ...]
    field: str
    resource: str
    name: str


def reference_parent(entry: Settings, path: str) -> tuple[Settings, str]:
    *parents, alias = path.split(".")
    for name in parents:
        entry = mapping(entry.get(name, {}), name)
    return entry, alias


@dataclass(frozen=True)
class Collection:
    name: str
    path: str
    identity: str | list[str]
    entries: dict[str, Settings]
    create: bool
    update: bool
    template: str | None
    variant: Variant | None
    references: dict[str, Reference]
    nested: dict[str, list[FieldReference]]
    requires: dict[str, str]
    after: set[str]
    kind: str | None
    settings: Settings
    identifier: str
    insert: Write | None
    write: Write | None
    children: dict[str, Child]
    parts: dict[str, Write]
    read_parts: frozenset[str]
    envelope: str | None
    key_query: str | None
    unordered_identity: frozenset[str]
    optional_identity: frozenset[str]
    ordered: bool
    identity_only: bool
    keyed: bool
    partial: bool
    pagination: Pagination | None
    remove: Removal | None = None
    identifier_type: IdentifierType | None = None

    def absent(self, key: str) -> bool:
        return bool(self.remove and self.entries.get(key, {}).get("absent"))

    def entry_schema(self, key: str) -> Settings:
        if self.keyed:
            return mapping(mapping(self.settings["properties"], self.name)[key], key)
        return self.settings

    @property
    def dependencies(self) -> set[str]:
        fields = {key for entry in self.entries.values() for key in entry}
        targets = set()
        for path, ref in self.references.items():
            for entry in self.entries.values():
                parent, alias = reference_parent(entry, path)
                if alias in parent:
                    targets.add(ref["resource"])
        targets.update(ref.resource for refs in self.nested.values() for ref in refs)
        return targets | {self.requires[key] for key in fields & self.requires.keys()}


@dataclass(frozen=True)
class Manifest:
    sections: list[Section]
    collections: list[Collection]


def validate(settings: object, desired: object, name: str) -> Settings:
    validator = Draft7Validator(mapping(settings, name))
    if not isinstance(desired, dict):
        raise TypeError(f"{name}: expected an object")
    error = next(validator.iter_errors(desired), None)
    if error is not None:
        # ValidationError messages can include the entire value, including secrets.
        path = ".".join([name, *map(str, error.absolute_path)])
        if error.validator == "required":
            missing = [
                key for key in error.validator_value if key not in error.instance
            ]
            raise ValueError(f"{path}: missing {', '.join(missing)}")
        raise ValueError(f"{path}: invalid setting ({error.validator})")
    return desired


def variant_items(
    entry: Settings, variant: Variant
) -> list[tuple[tuple[str, ...], Settings]]:
    if "group" not in variant:
        return [((), entry)]
    group = variant["group"]
    return [
        ((group, member), mapping(item, member))
        for member, item in mapping(entry.get(group, {}), group).items()
    ]


def nested_references(
    definition: CollectionSpec, entries: dict[str, Settings], variant: Variant | None
) -> dict[str, list[FieldReference]]:
    """Only declared names create dependencies. Numeric IDs pass through."""
    result: dict[str, list[FieldReference]] = {}
    if variant is None:
        return result
    selector = variant["discriminator"]
    fields = variant["fields"]
    templates = definition["implementations"]
    for key, entry in entries.items():
        for parents, item in variant_items(entry, variant):
            template = templates.get(str(item.get(selector)), {})
            for field, value in mapping(item.get(fields, {}), key).items():
                target = template.get(field, {}).get("reference")
                if isinstance(target, str) and isinstance(value, str):
                    result.setdefault(key, []).append(
                        FieldReference((*parents, fields), field, target, value)
                    )
    return result


def load_collection(name: str, raw: object, value: object) -> Collection:
    definition = validation.collection(name, raw)
    identity = definition["identity"]
    pattern = definition["pattern"]

    entries = {}
    schema = entry_schema(definition)
    ordered = definition.get("ordered", False)
    keyed = definition.get("keyed", False)
    if keyed:
        value = validate(schema, value, name)
    if ordered:
        value = {str(index): row for index, row in enumerate(rows(value, name), 1)}
    for key, fields in mapping(value, name).items():
        if not re.fullmatch(pattern, key):
            raise ValueError(f"{name}: invalid {identity} {key!r}")
        entries[key] = (
            mapping(fields, key) if keyed else validate(schema, fields, f"{name}.{key}")
        )

    variant = definition.get("variant")
    return Collection(
        name=name,
        path=definition["path"],
        identity=identity,
        ordered=ordered,
        keyed=keyed,
        partial=definition.get("partial", False),
        entries=entries,
        create=definition["create"],
        update=definition["update"],
        template=definition.get("template"),
        references=definition.get("references", {}),
        variant=variant,
        nested=nested_references(definition, entries, variant),
        requires=definition.get("requires", {}),
        after=set(definition.get("after", [])),
        remove=definition.get("remove"),
        kind=definition.get("kind"),
        settings=definition["settings"],
        identifier=str(definition.get("identifier", identity)),
        insert=Write(definition["insert"]) if "insert" in definition else None,
        write=Write(definition["write"]) if "write" in definition else None,
        children=definition.get("children", {}),
        parts={
            field: Write(spec) for field, spec in definition.get("parts", {}).items()
        },
        read_parts=frozenset(definition.get("readParts", [])),
        envelope=definition.get("envelope"),
        key_query=definition.get("keyQuery"),
        unordered_identity=frozenset(definition.get("unorderedIdentity", [])),
        optional_identity=frozenset(definition.get("optionalIdentity", [])),
        identity_only=definition.get("identityOnly", False),
        pagination=definition.get("pagination"),
        identifier_type=definition.get("identifierType"),
    )


def load_manifest(schema: Path, manifest: Path, *, offline: bool = False) -> Manifest:
    """Validate the entire declaration before allowing any writes."""
    model = mapping(json.loads(schema.read_bytes()), "schema")
    declared = read_config(manifest)
    if declared.keys() - {"settings", "resources"}:
        raise ValueError("Expected settings and resources in manifest")

    sections = []
    definitions = mapping(model.get("sections"), "sections")
    for name, value in mapping(declared.get("settings", {}), "settings").items():
        definition = validation.section(name, definitions.get(name))
        desired = validate(definition.get("settings"), value, name)
        if desired:
            if not offline:
                desired = resolve_secrets(definition["settings"], desired)
            sections.append(
                Section(
                    name,
                    definition["path"],
                    desired,
                    Write(definition["write"]),
                    definition.get("lists", {}),
                    definition.get("identifierType"),
                    partial=definition.get("partial", False),
                    replace_fields=frozenset(definition.get("replaceFields", [])),
                    restart=definition.get("restart", False),
                    read_method=definition.get("readMethod", "GET"),
                    envelope=definition.get("envelope"),
                )
            )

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
