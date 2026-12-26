"""Run one offline frontend over the shared declaration corpus."""

import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator

from apinix.json_schema import declaration_schema
from apinix.manifest import load_manifest

# Draft 7 normally ignores unknown keywords. Its recursive references apply
# this restriction to subschemas while leaving property names and data alone.
DECLARATION_SCHEMA = Draft7Validator(
    {**Draft7Validator.META_SCHEMA, "additionalProperties": False},
    format_checker=Draft7Validator.FORMAT_CHECKER,
)


def load_offline(model: Path, case: dict) -> bool:
    path = Path("manifest.json")
    path.write_text(json.dumps(case["declaration"]))
    try:
        manifest = load_manifest(model, path, offline=True)
    except (ValueError, TypeError):
        return False
    if "normalized" in case:
        settings = {s.name: s.desired for s in manifest.sections}
        resources = {
            c.name: list(c.entries.values()) if c.spec.get("ordered") else c.entries
            for c in manifest.collections
            if c.entries
        }
        expected = case["normalized"]
        if settings != expected.get("settings", {}) or resources != expected.get(
            "resources", {}
        ):
            raise AssertionError(f"{model}: {case['name']}: unexpected resolved values")
    return True


def check(frontend: str, root: Path) -> None:
    for path in sorted(root.glob("*/*/*/cases.json")):
        target = path.parent.relative_to(root)
        model = path.with_name("model.json")
        if frontend == "json-schema":
            schema = declaration_schema(json.loads(model.read_bytes()))
            error = next(DECLARATION_SCHEMA.iter_errors(schema), None)
            if error:
                raise ValueError(f"{target} {error.json_path}: {error.message}")
            accepts = Draft7Validator(schema).is_valid
        elif frontend != "cli":
            raise ValueError(f"Unknown frontend {frontend}")

        for case in json.loads(path.read_bytes()):
            if frontend == "cli":
                valid = load_offline(model, case)
            else:
                valid = accepts(case["declaration"])
            expected_valid = case["valid"]
            if frontend == "json-schema":
                expected_valid = case.get("jsonSchemaValid", expected_valid)
            if valid != expected_valid:
                expected = "reject" if valid else "accept"
                raise ValueError(
                    f"{frontend} {target}: {case['name']}: expected {expected}"
                )


if __name__ == "__main__":
    check(sys.argv[1], Path(sys.argv[2]))
