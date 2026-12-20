import json
import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from apinix_core.contract import Child, IdentifierType, Pagination, Variant

from .children import load_child
from .credentials import resolve_secrets
from .operations import Write, api_path, bindings
from .reconcile import Settings
from .records import mapping


@dataclass(frozen=True)
class Section:
    name: str
    path: str
    desired: Settings
    write: Write
    lists: dict[str, str]
    identifier_type: IdentifierType | None = None


@dataclass(frozen=True)
class Reference:
    resource: str
    field: str
    many: bool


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
    envelope: str | None
    key_query: str | None
    identity_only: bool
    pagination: Pagination | None
    identifier_type: IdentifierType | None = None

    @property
    def dependencies(self) -> set[str]:
        fields = {key for entry in self.entries.values() for key in entry}
        targets = set()
        for path, ref in self.references.items():
            for entry in self.entries.values():
                parent, alias = reference_parent(entry, path)
                if alias in parent:
                    targets.add(ref.resource)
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


def load_variant(value: object) -> Variant:
    spec = mapping(value, "variant")

    def field(name: str) -> str:
        result = spec.get(name)
        if not isinstance(result, str) or not result:
            raise ValueError(f"Invalid variant field {name}")
        return result

    variant: Variant = {
        "discriminator": field("discriminator"),
        "fields": field("fields"),
        "name": field("name"),
        "value": field("value"),
    }
    if "group" in spec:
        variant["group"] = field("group")
        variant["member"] = field("member")
    if "secrets" in spec:
        variant["secrets"] = field("secrets")
    omit = spec.get("omit", [])
    if not isinstance(omit, list) or not all(isinstance(key, str) for key in omit):
        raise TypeError("Expected a list of template fields to omit")
    variant["omit"] = omit
    return variant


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
    definition: Settings, entries: dict[str, Settings], variant: Variant | None
) -> dict[str, list[FieldReference]]:
    """Only declared names create dependencies. Numeric IDs pass through."""
    result: dict[str, list[FieldReference]] = {}
    if variant is None:
        return result
    selector = variant["discriminator"]
    fields = variant["fields"]
    templates = mapping(definition["implementations"], "implementations")
    for key, entry in entries.items():
        for parents, item in variant_items(entry, variant):
            template = mapping(templates.get(str(item.get(selector)), {}), key)
            for field, value in mapping(item.get(fields, {}), key).items():
                target = mapping(template.get(field, {}), field).get("reference")
                if isinstance(target, str) and isinstance(value, str):
                    result.setdefault(key, []).append(
                        FieldReference((*parents, fields), field, target, value)
                    )
    return result


def pagination(definition: Settings) -> Pagination | None:
    if "pagination" not in definition:
        return None
    fields = bindings(definition["pagination"])
    if fields.keys() != {"query", "page", "total"} or "envelope" not in definition:
        raise ValueError("Incomplete pagination bindings")
    return {"page": fields["page"], "total": fields["total"], "query": fields["query"]}


def load_identity(name: str, identity: object) -> str | list[str]:
    if isinstance(identity, str):
        return identity
    if (
        isinstance(identity, list)
        and identity
        and all(isinstance(field, str) for field in identity)
    ):
        return identity
    raise TypeError(f"{name}: expected a collection identity")


def identifier_type(value: object) -> IdentifierType | None:
    if value is None:
        return None
    if value == "integer":
        return "integer"
    if value == "string":
        return "string"
    raise ValueError("Invalid identifier type")


def load_collection(name: str, definition: Settings, value: object) -> Collection:
    identity = load_identity(name, definition.get("identity"))
    pattern = definition.get("pattern")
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
    after = definition.get("after", [])
    kind = definition.get("kind")
    if not isinstance(after, list) or not all(isinstance(item, str) for item in after):
        raise TypeError(f"{name}: invalid ordering dependencies")
    if kind is not None and not isinstance(kind, str):
        raise TypeError(f"{name}: invalid collection kind")

    variant = load_variant(definition["variant"]) if "variant" in definition else None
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
        variant=variant,
        nested=nested_references(definition, entries, variant),
        requires=bindings(definition.get("requires", {})),
        after=set(after),
        kind=kind,
        settings=mapping(definition["settings"], name),
        identifier=str(definition.get("identifier", identity)),
        insert=Write.load(definition["insert"]) if "insert" in definition else None,
        write=Write.load(definition["write"]) if "write" in definition else None,
        children={
            key: load_child(spec)
            for key, spec in mapping(definition.get("children", {}), name).items()
        },
        parts={
            field: Write.load(spec)
            for field, spec in mapping(definition.get("parts", {}), name).items()
        },
        envelope=str(definition["envelope"]) if "envelope" in definition else None,
        key_query=str(definition["keyQuery"]) if "keyQuery" in definition else None,
        identity_only=definition.get("identityOnly") is True,
        pagination=pagination(definition),
        identifier_type=identifier_type(definition.get("identifierType")),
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
            desired = resolve_secrets(mapping(definition["settings"], name), desired)
            sections.append(
                Section(
                    name,
                    api_path(definition, name),
                    desired,
                    Write.load(definition.get("write")),
                    bindings(definition.get("lists", {})),
                    identifier_type(definition.get("identifierType")),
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
