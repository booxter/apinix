"""Build one deterministic corpus for each application, release and API."""

import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path

from fields import Example, Field, examples, sample
from implementations import PATH, implementation_cases


def parent_of(entry: Field, path: str) -> tuple[Field, str]:
    *parents, alias = path.split(".")
    for name in parents:
        entry = entry[name]
    return entry, alias


def reference_cases(definition: Field, complete: Field) -> Iterator[Example]:
    references = definition.get("references", {})
    aliases = {}
    for path in references:
        parent, alias = parent_of(complete, path)
        aliases[path] = parent.pop(alias)

    for path, ref in references.items():
        entry = deepcopy(complete)
        parent, alias = parent_of(entry, path)
        parent[alias] = aliases[path]
        yield f"{path} with {ref['field']}", False, deepcopy(entry)
        del parent[ref["field"]]
        yield f"{path} instead of {ref['field']}", True, entry


def entry_field(definition: Field) -> Field:
    field = definition["settings"]
    identity = definition.get("identity")
    if not isinstance(identity, list):
        return field
    required = set(identity) - set(definition.get("optionalIdentity", []))
    required.update(field.get("required", []))
    return {**field, "required": sorted(required)}


def minimal(definition: Field) -> Field:
    field = entry_field(definition)
    return {key: sample(field["properties"][key]) for key in field.get("required", [])}


def removals(definition: Field) -> Iterator[Example]:
    entry = {**minimal(definition), "absent": True}
    yield "remove", True, entry
    identity = definition["identity"]
    for key, field in definition["settings"]["properties"].items():
        if key not in entry:
            allowed = isinstance(identity, list) and key in identity
            yield f"remove with {key}", allowed, entry | {key: sample(field)}


def entries(definition: Field) -> Iterator[Example]:
    field = entry_field(definition)
    complete = sample(field)
    if isinstance(complete, dict):
        yield from reference_cases(definition, complete)
    yield "complete", True, complete
    if "remove" in definition:
        yield from removals(definition)
    for rule, valid, value in examples(field):
        # A name can supply a required identity in place of its ID.
        if isinstance(value, dict):
            for alias, ref in definition.get("references", {}).items():
                if alias in value:
                    value.pop(ref["field"], None)
        yield rule, valid, value
    if "fieldLayout" in definition:
        yield from implementation_cases(definition)


def sample_key(definition: Field) -> str:
    pattern = re.compile(definition["pattern"])
    return next(k for k in ("sample", "/sample", "a" * 32) if pattern.fullmatch(k))


def collections(definition: Field) -> Iterator[Example]:
    if definition.get("fixedKeys"):
        yield from entries(definition)
        return
    if definition.get("ordered"):
        yield "wrong collection type", False, {}
        yield "empty collection", True, []
        yield "duplicate entries", False, [minimal(definition)] * 2
        for rule, valid, entry in entries(definition):
            yield rule, valid, [entry]
        return

    pattern = re.compile(definition["pattern"])
    key = sample_key(definition)
    yield "wrong collection type", False, []
    yield "empty collection", True, {}
    for invalid in ("", "INVALID", key + "\n", key + "\r", key + "\nother"):
        if "\n" in invalid or "\r" in invalid or not pattern.fullmatch(invalid):
            yield (
                f"invalid key {invalid!r}",
                False,
                {invalid: minimal(definition)},
            )
    for rule, valid, entry in entries(definition):
        yield rule, valid, {key: entry}


def beyond_draft7(name: str, resources: Field) -> Field:
    """Draft 7 cannot compare arbitrary names or values across objects."""
    return {
        "name": name,
        "valid": False,
        "jsonSchemaValid": True,
        "declaration": {"resources": resources},
    }


def duplicate_identities(name: str, definition: Field) -> Iterator[Field]:
    entry = minimal(definition)
    if definition.get("ordered"):
        properties = definition["settings"]["properties"]
        for key, field in properties.items():
            if key not in definition["identity"] and key not in entry:
                yield beyond_draft7(
                    f"{name}: duplicate identity",
                    {name: [entry, entry | {key: sample(field)}]},
                )
                return
        return

    first = sample_key(definition)
    second = next(
        key
        for key in ("other", "/other", "b" * 32)
        if re.fullmatch(definition["pattern"], key)
    )
    yield beyond_draft7(
        f"{name}: duplicate identity", {name: {first: entry, second: entry}}
    )
    for key in definition.get("unorderedIdentity", []):
        field = definition["settings"]["properties"][key]
        if field.get("dynamicChoices", {}).get("many"):
            mixed = entry | {key: ["a", 2]}
            yield {
                "name": f"{name}: mixed {key}",
                "valid": True,
                "declaration": {"resources": {name: {first: mixed}}},
            }
            yield beyond_draft7(
                f"{name}: reordered mixed {key}",
                {name: {first: mixed, second: entry | {key: [2, "a"]}}},
            )
        elif field["type"] == "array":
            yield beyond_draft7(
                f"{name}: reordered {key}",
                {name: {first: entry | {key: [1, 2]}, second: entry | {key: [2, 1]}}},
            )
        # References can be lists even when the API encodes IDs in a string.
        for alias, ref in definition.get("references", {}).items():
            if ref["field"] != key or not ref["many"]:
                continue
            named = entry.copy()
            named.pop(key, None)
            yield beyond_draft7(
                f"{name}: reordered {alias}",
                {
                    name: {
                        first: named | {alias: ["a", "b"]},
                        second: named | {alias: ["b", "a"]},
                    }
                },
            )


def rank_cases(name: str, definition: Field) -> Iterator[Field]:
    rank = definition["rankField"]
    first = minimal(definition)
    second = first.copy()
    identity = definition["identity"]
    if isinstance(identity, list):
        key = identity[0]
        first[key], second[key] = [1], [2]
    entries = {"first": first | {rank: 1}, "second": second | {rank: 2}}
    yield {
        "name": f"{name}: consecutive ranks",
        "valid": True,
        "declaration": {"resources": {name: entries}},
    }
    yield beyond_draft7(f"{name}: rank gap", {name: {"second": entries["second"]}})
    yield beyond_draft7(
        f"{name}: duplicate rank",
        {name: {**entries, "second": second | {rank: 1}}},
    )


def removed_targets(resources: Field) -> Iterator[Field]:
    for name, definition in resources.items():
        for path, ref in definition.get("references", {}).items():
            target = ref["resource"]
            other = resources[target]
            if "remove" not in other:
                continue
            key = sample_key(other)
            value = [key] if ref["many"] else key
            entry = minimal(definition)
            entry.pop(ref["field"], None)
            *parents, alias = path.split(".")
            parent = entry
            for part in parents:
                parent = parent.setdefault(part, {})
            parent[alias] = value
            yield beyond_draft7(
                f"{name}: {path} references removed {target}",
                {
                    name: {sample_key(definition): entry},
                    target: {key: minimal(other) | {"absent": True}},
                },
            )


def named_choices(resource: str, definition: Field) -> Iterator[Field]:
    layout = definition["fieldLayout"]

    def declaration(implementation: str, key: str, value: object) -> Field:
        entry = {layout["selector"]: implementation, layout["fields"]: {key: value}}
        if "group" in layout:
            entry = {layout["group"]: {"sample": entry}}
        return {"resources": {resource: {sample_key(definition): entry}}}

    for implementation, fields in definition["fieldsByImplementation"].items():
        for key, field in fields.items():
            options = field.get("selectOptions", [])
            counts = Counter(item["name"] for item in options)
            label = f"{resource}.{implementation}.{key}"
            for name, count in counts.items():
                if count > 1:
                    yield {
                        "name": f"{label} ambiguous {name}",
                        "valid": False,
                        "declaration": declaration(implementation, key, name),
                    }
            unique = [item for item in options if counts[item["name"]] == 1]
            if not unique:
                continue
            name, value = unique[0]["name"], unique[0]["value"]
            other = options[-1]["value"]
            for rule, raw, expected in (
                ("name", name, value),
                ("mixed", [name, other, value], [value, other, value]),
            ):
                yield {
                    "name": f"{label} {rule}",
                    "valid": True,
                    "declaration": declaration(implementation, key, raw),
                    "normalized": declaration(implementation, key, expected),
                }


def named_ids(resource: str, definition: Field) -> Iterator[Field]:
    def declaration(field: str, value: object) -> Field:
        entry = minimal(definition) | {field: value}
        entries = (
            [entry] if definition.get("ordered") else {sample_key(definition): entry}
        )
        return {"resources": {resource: entries}}

    for field, model in definition["settings"].get("properties", {}).items():
        if "namedIds" not in model:
            continue
        for name, identifier in model["namedIds"].items():
            expected = identifier
            cases = {"shorthand": name}
            if model["type"] == "object":
                expected = {"name": name, "id": identifier}
                cases["name only"] = {"name": name}
                cases["ID only"] = {"id": identifier}
            for rule, value in cases.items():
                yield {
                    "name": f"{resource}.{field} {name} {rule}",
                    "valid": True,
                    "declaration": declaration(field, value),
                    "normalized": declaration(field, expected),
                }


def named_settings(sections: Field) -> Iterator[Field]:
    for section, definition in sections.items():
        for field, spec in definition["settings"].get("properties", {}).items():
            for name, value in spec.get("namedIds", {}).items():
                yield {
                    "name": f"{section}.{field} {name}",
                    "valid": True,
                    "declaration": {"settings": {section: {field: name}}},
                    "normalized": {"settings": {section: {field: value}}},
                }


def invalid_in_isolation(definition: Field, value: Field) -> bool:
    # Single-collection samples omit dependencies and may leave a rank gap.
    if "requiresEnabled" in definition:
        return any(
            entry.keys() & definition["requiresEnabled"].keys()
            for entry in value.values()
        )
    if "rankField" in definition:
        return any(
            entry.get(definition["rankField"], 1) != 1 for entry in value.values()
        )
    return False


def generated(model: Field) -> Iterator[Field]:
    for group, definitions, probes in (
        ("settings", model["sections"], entries),
        ("resources", model["resources"], collections),
    ):
        for name, definition in definitions.items():
            for rule, valid, value in probes(definition):
                label = f"{group}.{name}: {rule}"
                if valid and invalid_in_isolation(definition, value):
                    yield beyond_draft7(label, {name: value})
                    continue
                yield {
                    "name": label,
                    "valid": valid,
                    "declaration": {group: {name: value}},
                }

    yield from named_settings(model["sections"])
    yield from removed_targets(model["resources"])
    for name, definition in model["resources"].items():
        yield from named_ids(name, definition)
        if "rankField" in definition:
            yield from rank_cases(name, definition)
        if isinstance(definition["identity"], list):
            yield from duplicate_identities(name, definition)
        layout = definition.get("fieldLayout", {})
        if layout:
            yield from named_choices(name, definition)
        if "secrets" in layout:
            entry = {
                layout["fields"]: {"customField": "sample"},
                layout["secrets"]: {"customField": PATH},
            }
            yield beyond_draft7(
                f"{name}: custom field from both sources",
                {name: {sample_key(definition): entry}},
            )


def generate(schemas: Path, output: Path) -> None:
    files = sorted(schemas.glob("*/*/*.json"))
    if not files:
        raise ValueError(f"No models in {schemas}")
    for source in files:
        target = source.relative_to(schemas).with_suffix("")
        directory = output / target
        directory.mkdir(parents=True)
        (directory / "model.json").symlink_to(source.resolve())
        cases = list(generated(json.loads(source.read_bytes())))
        if not cases:
            raise ValueError(f"{target}: no validation cases")
        (directory / "cases.json").write_text(json.dumps(cases))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
