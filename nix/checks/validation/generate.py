"""Build one deterministic corpus for each application, release and API."""

import json
import re
import sys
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


def entries(definition: Field) -> Iterator[Example]:
    field = definition["settings"]
    complete = sample(field)
    if isinstance(complete, dict):
        yield from reference_cases(definition, complete)
    yield "complete", True, complete
    yield from examples(field)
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
        for rule, valid, entry in entries(definition):
            yield rule, valid, [entry]
        return

    pattern = re.compile(definition["pattern"])
    key = sample_key(definition)
    yield "wrong collection type", False, []
    yield "empty collection", True, {}
    for invalid in ("", "INVALID"):
        if not pattern.fullmatch(invalid):
            yield (
                f"invalid key {invalid!r}",
                False,
                {invalid: sample(definition["settings"])},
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


def generated(model: Field) -> Iterator[Field]:
    for group, definitions, probes in (
        ("settings", model["sections"], entries),
        ("resources", model["resources"], collections),
    ):
        for name, definition in definitions.items():
            for rule, valid, value in probes(definition):
                yield {
                    "name": f"{group}.{name}: {rule}",
                    "valid": valid,
                    "declaration": {group: {name: value}},
                }

    for name, definition in model["resources"].items():
        layout = definition.get("fieldLayout", {})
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
