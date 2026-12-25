"""Build one deterministic corpus for each application, release and API."""

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from fields import Example, Field, examples, sample
from providers import providers


def entries(definition: Field) -> Iterator[Example]:
    field = definition["settings"]
    yield "complete", True, sample(field)
    yield from examples(field)
    if "variant" in definition:
        yield from providers(definition)


def collections(definition: Field) -> Iterator[Example]:
    if definition.get("keyed"):
        yield from entries(definition)
        return
    if definition.get("ordered"):
        yield "wrong collection type", False, {}
        yield "empty collection", True, []
        for rule, valid, entry in entries(definition):
            yield rule, valid, [entry]
        return

    pattern = re.compile(definition["pattern"])
    key = next(k for k in ("sample", "/sample", "a" * 32) if pattern.fullmatch(k))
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


def generate(schemas: Path, examples: Path, output: Path) -> None:
    handwritten = json.loads(examples.read_bytes())
    files = sorted(schemas.glob("*/*/*.json"))
    if not files:
        raise ValueError(f"No models in {schemas}")
    for source in files:
        target = source.relative_to(schemas).with_suffix("")
        directory = output / target
        directory.mkdir(parents=True)
        (directory / "model.json").symlink_to(source.resolve())
        cases = [*handwritten, *generated(json.loads(source.read_bytes()))]
        names = set()
        for case in cases:
            name = case["name"]
            if not name or name in names or type(case["valid"]) is not bool:
                raise ValueError(f"{target}: invalid or duplicate case {name!r}")
            names.add(name)
        if not cases:
            raise ValueError(f"{target}: no validation cases")
        (directory / "cases.json").write_text(json.dumps(cases, indent=2) + "\n")
        print(f"{target}: {len(cases)} cases")  # noqa: T201


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
