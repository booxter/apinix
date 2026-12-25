"""Apply a family's handwritten examples to every generated model corpus."""

import json
import sys
from pathlib import Path


def combine(generated: Path, examples: Path, output: Path) -> None:
    handwritten = json.loads(examples.read_bytes())
    for source in sorted(generated.glob("*/*/*/cases.json")):
        target = source.parent.relative_to(generated)
        cases = [*handwritten, *json.loads(source.read_bytes())]
        names = set()
        for case in cases:
            name = case["name"]
            if not isinstance(name, str) or not name.strip() or name in names:
                raise ValueError(f"{target}: invalid or duplicate name {name!r}")
            names.add(name)
            if type(case["valid"]) is not bool or not isinstance(
                case["declaration"], dict
            ):
                raise ValueError(f"{target}: invalid case {name!r}")

        directory = output / target
        directory.mkdir(parents=True)
        (directory / "model.json").symlink_to(source.with_name("model.json").resolve())
        (directory / "cases.json").write_text(json.dumps(cases, indent=2) + "\n")
        print(f"{target}: {len(cases)} cases")  # noqa: T201


if __name__ == "__main__":
    combine(*map(Path, sys.argv[1:]))
