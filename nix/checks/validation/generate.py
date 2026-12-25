"""Build one deterministic corpus for each application, release and API."""

import json
import sys
from collections.abc import Iterator
from pathlib import Path

from fields import Field, examples, sample


def generated(model: Field) -> Iterator[Field]:
    for section, definition in model["sections"].items():
        field = definition["settings"]
        yield {
            "name": f"settings.{section}: complete",
            "valid": True,
            "declaration": {"settings": {section: sample(field)}},
        }
        for rule, valid, value in examples(field):
            yield {
                "name": f"settings.{section}: {rule}",
                "valid": valid,
                "declaration": {"settings": {section: value}},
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
