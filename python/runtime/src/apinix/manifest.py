import json
import re
from collections.abc import Generator, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft7Validator

from apinix_core import validation
from apinix_core.contract import FieldLayout, IdentifierType
from apinix_core.model import Collection as CollectionSpec

from .choices import choice_names, resolve_choice
from .credentials import embed_secrets, read_runtime_file, resolve_secrets
from .declaration import read_config
from .json_schema import (
    RESOURCE_FILE,
    entry_schema,
    setting_formats,
    settings_files,
    settings_schema,
)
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
    private: bool = False
    targets: tuple["FieldReference", ...] = ()

    def references(self) -> Iterator[tuple[str, str]]:
        for ref in self.targets:
            yield ref.resource, ref.name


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
    spec: CollectionSpec
    entries: dict[str, Settings]
    nested: dict[str, list[FieldReference]]
    ranked: list[str]
    private: bool = False

    def absent(self, key: str) -> bool:
        return "remove" in self.spec and bool(self.entries.get(key, {}).get("absent"))

    def entry_schema(self, key: str) -> Settings:
        settings = self.spec["settings"]
        if self.spec.get("fixedKeys"):
            return mapping(mapping(settings["properties"], self.name)[key], key)
        return settings

    def references(self) -> Iterator[tuple[str, str]]:
        for path, ref in self.spec.get("references", {}).items():
            for entry in self.entries.values():
                parent, alias = reference_parent(entry, path)
                if alias not in parent:
                    continue
                value = parent[alias]
                for key in value if isinstance(value, list) else [value]:
                    yield ref["resource"], str(key)
        for refs in self.nested.values():
            for field in refs:
                yield field.resource, field.name

    @property
    def dependencies(self) -> set[str]:
        fields = {key for entry in self.entries.values() for key in entry}
        targets = {target for target, _ in self.references()}
        requires = self.spec.get("requires", {}) | self.spec.get("requiresEnabled", {})
        return targets | {requires[key] for key in fields & requires.keys()}


@dataclass(frozen=True)
class Manifest:
    sections: list[Section]
    collections: list[Collection]
    skipped: tuple[str, ...] = ()
    skipped_settings: tuple[str, ...] = ()


class RestartRequiredError(ValueError):
    """The server must restart before reconciliation can continue."""


@contextmanager
def private_errors(message: str) -> Generator[None]:
    # Even an unrelated handler can quote a private reference or an HTTP URL.
    try:
        yield
    except RestartRequiredError:
        raise RestartRequiredError("Restart the service and reapply") from None
    except Exception:  # noqa: BLE001 - third-party errors may also contain private data
        raise ValueError(message) from None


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


def implementation_entries(
    entry: Settings, layout: FieldLayout
) -> list[tuple[tuple[str, ...], Settings]]:
    if "group" not in layout:
        return [((), entry)]
    group = layout["group"]
    return [
        ((group, member), mapping(item, member))
        for member, item in mapping(entry.get(group, {}), group).items()
    ]


def resolve_fields(
    definition: CollectionSpec, entries: dict[str, Settings]
) -> dict[str, list[FieldReference]]:
    """Resolve static choices now and record references that need live state."""
    result: dict[str, list[FieldReference]] = {}
    layout = definition.get("fieldLayout")
    if layout is None:
        return result
    selector = layout["selector"]
    fields = layout["fields"]
    fields_by_implementation = definition["fieldsByImplementation"]
    for key, entry in entries.items():
        for parents, item in implementation_entries(entry, layout):
            selected_fields = fields_by_implementation.get(str(item.get(selector)), {})
            inline = mapping(item.get(fields, {}), key)
            # Draft 7 can enumerate known fields but cannot compare arbitrary
            # plugin keys across the two maps.
            if not selected_fields and "secrets" in layout:
                files = mapping(item.get(layout["secrets"], {}), key)
                if inline.keys() & files.keys():
                    raise ValueError(f"{key}: choose inline fields or files per field")
            for field, value in inline.items():
                model = selected_fields.get(field, {})
                if "selectOptions" in model:
                    names = choice_names(rows(model["selectOptions"], field))
                    inline[field] = resolve_choice(field, value, names)
                target = model.get("reference")
                if isinstance(target, str) and isinstance(value, str):
                    result.setdefault(key, []).append(
                        FieldReference((*parents, fields), field, target, value)
                    )
    return result


def identity_values(
    row: Settings,
    fields: list[str],
    unordered: frozenset[str],
    aliases: dict[str, str] | None = None,
) -> Settings:
    result: Settings = {}
    for field in fields:
        alias = aliases.get(field) if aliases else None
        source = alias if alias and alias in row else field
        value = row.get(source)
        # Names cannot be compared to IDs until planning. An empty list
        # represents the same identity in either spelling.
        by_name = source != field and value != []
        if field in unordered and isinstance(value, list):
            value = frozenset(value)
        result[field] = (source, value) if by_name else value
    return result


def check_identities(
    name: str, spec: CollectionSpec, entries: dict[str, Settings]
) -> None:
    fields = spec["identity"]
    if isinstance(fields, str):
        return
    unordered = frozenset(spec.get("unorderedIdentity", []))
    aliases = {
        ref["field"]: alias
        for alias, ref in spec.get("references", {}).items()
        if "." not in alias
    }
    seen: list[Settings] = []
    for key, entry in entries.items():
        identity = identity_values(entry, fields, unordered, aliases)
        if identity in seen:
            raise ValueError(f"{name}.{key}: duplicate identity")
        seen.append(identity)


def ranked_entries(
    name: str, spec: CollectionSpec, entries: dict[str, Settings]
) -> list[str]:
    if "rankField" not in spec:
        return []
    field = spec["rankField"]
    ranked = []
    for key, entry in entries.items():
        if field in entry:
            rank = entry[field]
            if type(rank) is not int:
                raise TypeError(f"{name}.{key}.{field}: expected an integer")
            ranked.append((rank, key))
    ranked.sort()
    for expected, (rank, _) in enumerate(ranked, 1):
        if rank != expected:
            raise ValueError(
                f"{name}.{field}: ranks must start at 1 without gaps or duplicates"
            )
    return [key for _, key in ranked]


def flag_mask(flags: Settings, names: list[str]) -> int:
    mask = 0
    for name in names:
        value = flags[name]
        if not isinstance(value, int):
            raise TypeError(f"Invalid flag value for {name}")
        mask |= value
    return mask


def resolve_static_choices(schema: Settings, entry: Settings) -> None:
    properties = mapping(schema.get("properties", {}), "properties")
    for key, value in entry.items():
        field = properties.get(key)
        if isinstance(field, dict):
            entry[key] = resolve_static_value(field, key, value)


def resolve_static_value(field: Settings, key: str, value: object) -> object:
    if value == {}:
        return value
    if "namedFlags" in field and isinstance(value, list):
        return flag_mask(mapping(field["namedFlags"], key), value)
    if "namedIds" in field:
        return named_id(field, key, value)
    if isinstance(value, list) and "items" in field:
        item = mapping(field["items"], key)
        return [resolve_static_value(item, key, element) for element in value]
    if isinstance(value, dict) and "properties" in field:
        resolve_static_choices(field, value)
    return value


def named_id(field: Settings, key: str, value: object) -> object:
    ids = mapping(field["namedIds"], key)
    if field["type"] != "object":
        return ids.get(value, value) if isinstance(value, str) else value

    selected = {"name": value} if isinstance(value, str) else mapping(value, key)
    # Validation guarantees that the supplied fields match a single pair.
    for name, identifier in ids.items():
        pair = {"name": name, "id": identifier}
        if selected.items() <= pair.items():
            return pair
    raise ValueError(f"Unknown {key}")


def load_collection(
    name: str, raw: object, value: object, *, private: bool = False
) -> Collection:
    definition = validation.collection(name, raw)
    identity = definition["identity"]
    pattern = definition["pattern"]

    entries = {}
    schema = entry_schema(definition, private=private)
    fixed_keys = definition.get("fixedKeys", False)
    if fixed_keys:
        value = validate(schema, value, name)
        if private:
            embed_secrets(definition["settings"], value)
    if definition.get("ordered"):
        value = {str(index): row for index, row in enumerate(rows(value, name), 1)}
    for key, fields in mapping(value, name).items():
        if "\n" in key or "\r" in key or not re.fullmatch(pattern, key):
            raise ValueError(f"{name}: invalid {identity} {key!r}")
        entries[key] = (
            mapping(fields, key)
            if fixed_keys
            else validate(schema, fields, f"{name}.{key}")
        )
        if private and not fixed_keys:
            embed_secrets(definition["settings"], entries[key])
        resolve_static_choices(definition["settings"], entries[key])

    check_identities(name, definition, entries)
    return Collection(
        name=name,
        spec=definition,
        entries=entries,
        nested=resolve_fields(definition, entries),
        ranked=ranked_entries(name, definition, entries),
        private=private,
    )


def file_options(source: object) -> Settings:
    if isinstance(source, str):
        return {"path": source}
    return mapping(source, "file")


def load_settings(
    name: str, schema: Settings, inline: object, files: Settings, *, offline: bool
) -> Settings:
    desired = mapping(inline, name).copy()
    formats = setting_formats(schema) if files else {}
    if files:
        validate(settings_files(formats), files, f"settingsFiles.{name}")
    if desired.keys() & files.keys():
        raise ValueError(f"Choose settings or settingsFiles per field in {name}")

    private = bool(files) and not offline
    guard = private_errors(f"Cannot load private settings for {name}")
    with guard if private else nullcontext():
        values = {}
        if private:
            values = {
                key: read_runtime_file(file_options(source), formats[key])
                for key, source in files.items()
            }
        model = settings_schema(schema, private_fields=frozenset(files))
        validate(model, desired | values, name)
        if private:
            # Only file-backed fields may contain embedded credentials.
            embed_secrets(schema, values)
            desired.update(values)
        resolve_static_choices(schema, desired)
        return desired if offline else resolve_secrets(schema, desired)


def setting_references(schema: Settings, desired: Settings) -> Iterator[FieldReference]:
    properties = mapping(schema.get("properties", {}), "properties")
    for key, value in desired.items():
        field = mapping(properties.get(key, {}), key)
        if isinstance(value, str) and "reference" in field:
            yield FieldReference((), key, str(field["reference"]), value)


def load_manifest(schema: Path, manifest: Path, *, offline: bool = False) -> Manifest:
    """Validate the entire declaration before allowing any writes."""
    model = mapping(json.loads(schema.read_bytes()), "schema")
    declared = read_config(manifest)
    if declared.keys() - {"settings", "settingsFiles", "resources", "resourceFiles"}:
        raise ValueError(
            "Expected settings, settingsFiles, resources or resourceFiles in manifest"
        )

    files = mapping(declared.get("resourceFiles", {}), "resourceFiles")
    sections = []
    definitions = mapping(model.get("sections"), "sections")
    inline = mapping(declared.get("settings", {}), "settings")
    sources = mapping(declared.get("settingsFiles", {}), "settingsFiles")
    skipped = []
    for name in inline | sources:
        definition = validation.section(name, definitions.get(name))
        fields = mapping(sources.get(name, {}), name)
        desired = load_settings(
            name, definition["settings"], inline.get(name, {}), fields, offline=offline
        )
        if offline:
            skipped.extend(f"{name}.{key}" for key in fields)
        if desired:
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
                    private=bool(fields),
                    targets=tuple(setting_references(definition["settings"], desired)),
                )
            )

    collections = load_collections(
        model, declared, files, offline=offline, sections=sections
    )
    return Manifest(
        sections, collections, tuple(files) if offline else (), tuple(skipped)
    )


def load_collections(
    model: Settings,
    declared: Settings,
    files: Settings,
    *,
    offline: bool,
    sections: Sequence[Section] = (),
) -> list[Collection]:
    resources = mapping(model.get("resources", {}), "resources")
    inline = mapping(declared.get("resources", {}), "resources")
    if files.keys() & inline.keys():
        raise ValueError("Choose resources or resourceFiles per collection")
    collections = {}
    for name, value in inline.items():
        collection = load_collection(name, mapping(resources.get(name), name), value)
        if collection.entries:
            collections[name] = collection
    for name, source in files.items():
        if name not in resources:
            raise ValueError(f"Unknown resourceFiles collection: {name}")
        options = file_options(source)
        spec = validate(RESOURCE_FILE, options, f"resourceFiles.{name}")
        if offline:
            continue
        with private_errors(f"Cannot load private collection {name}"):
            value = read_runtime_file(spec)
            collection = load_collection(name, resources[name], value, private=True)
            if collection.entries:
                collections[name] = collection

    for collection in collections.values():
        check_enabled_entries(collection, collections, set(files) if offline else set())
    return include_dependencies(resources, collections, sections)


def check_enabled_entries(
    collection: Collection, collections: dict[str, Collection], skipped: set[str]
) -> None:
    for field, target in collection.spec.get("requiresEnabled", {}).items():
        if target in skipped:
            continue
        entries = collections[target].entries if target in collections else {}
        for entry in collection.entries.values():
            if field not in entry:
                continue
            dependency = entries.get(str(entry[field]))
            if dependency is None or dependency.get("enabled") is False:
                raise ValueError(
                    f"{collection.name}.{field} requires a declared, enabled "
                    f"entry in {target}"
                )


def include_dependencies(
    resources: Settings, collections: dict[str, Collection], sections: Sequence[Section]
) -> list[Collection]:
    dependencies = {dep for item in collections.values() for dep in item.dependencies}
    dependencies.update(
        target for section in sections for target, _ in section.references()
    )

    # References may select an existing resource we don't manage.
    for target in sorted(dependencies - collections.keys()):
        collections[target] = load_collection(
            target, mapping(resources.get(target), target), {}
        )
    for source in [*sections, *collections.values()]:
        for target, key in source.references():
            if collections[target].absent(key):
                if source.private or collections[target].private:
                    raise ValueError(
                        f"{source.name}: reference to removed entry in {target}"
                    )
                raise ValueError(f"{source.name}: reference to removed {target}.{key}")

    return list(collections.values())
