"""Exercise every committed release without a server or discovery program."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from jsonschema import Draft7Validator
from openapi_spec_validator import validate

from apinix.json_schema import declaration_schema
from apinix.manifest import load_manifest
from apinix_schema.cli import main
from apinix_schema.components import Schema, mapping

SERVICES = Path(__file__).resolve().parents[2] / "services"
CASES = json.loads((SERVICES.parent / "lib/tests/validation.json").read_bytes())

# Each exception needs a rationale and consumer in ARCHITECTURE.md.
APINIX_EXTENSIONS = {"x-apinix-source"}

# Review new keywords here before publishing an option that ignores them.
OPTION_TYPES = {
    "type",
    "enum",
    "format",
    "properties",
    "items",
    "additionalProperties",
    "minimum",
    "maximum",
    "minLength",
    "pattern",
    "selectOptions",
    "reference",
}
MERGED_CHECKS = {
    "required",
    "minItems",
    "uniqueItems",
    "propertyNames",
    "if",
    "then",
    "else",
}
RUNTIME_ONLY = {"onCreate", "immutable", "createOnly", "secretFor", "wire", "lists"}
ANNOTATIONS = {
    "default",
    "description",
    "example",
    "helpLink",
    "deprecated",
    "nullable",
    "readOnly",
    "x-apinix-source",
}


def check_conditions(field: Schema) -> None:
    if "propertyNames" in field:
        names = mapping(field["propertyNames"])
        assert names.keys() <= {"pattern", "not"}
        assert names.get("pattern") in (None, "^[^/]+$")
        assert mapping(names.get("not", {})).keys() <= {"enum"}
    if not field.keys() & {"if", "then", "else"}:
        return
    condition = mapping(field["if"])
    assert condition.keys() == {"properties"}
    for selector in mapping(condition["properties"]).values():
        assert mapping(selector).keys() == {"const"}
    positive = mapping(field["then"])
    assert positive.keys() <= {"oneOf", "properties"}
    choices = positive["oneOf"]
    assert isinstance(choices, list)
    for choice in choices:
        assert mapping(choice).keys() == {"required"}
    for rule in mapping(positive.get("properties", {})).values():
        assert mapping(rule).keys() <= {"minItems"}
    negative = mapping(field["else"])
    assert negative.keys() == {"not"}
    assert mapping(negative["not"]).keys() == {"required"}


def check_constraints(field: Schema) -> None:
    unknown = field.keys() - OPTION_TYPES - MERGED_CHECKS - RUNTIME_ONLY - ANNOTATIONS
    assert not unknown, f"Unclassified settings constraints: {sorted(unknown)}"
    # These selectors replace the ordinary scalar type in the module.
    if field.keys() & {"enum", "reference", "selectOptions"}:
        assert not field.keys() & {"minimum", "maximum", "minLength", "pattern"}
    if field.keys() & {"minimum", "maximum"}:
        assert field.get("type") in ("number", "integer")
    if field.keys() & {"minLength", "pattern"}:
        assert field.get("type") == "string"
    assert field.get("minLength") in (None, 1)
    assert field.get("pattern") in (None, "^/")
    check_conditions(field)
    for child in mapping(field.get("properties", {})).values():
        check_constraints(mapping(child))
    for key in ("items", "additionalProperties"):
        if isinstance(field.get(key), dict):
            check_constraints(mapping(field[key]))


@pytest.mark.parametrize("schema", sorted(SERVICES.glob("*/schemas/*/*/*.json")))
def test_evaluation_coverage(schema: Path) -> None:
    model = json.loads(schema.read_bytes())
    for group in ("sections", "resources"):
        for definition in model[group].values():
            check_constraints(definition["settings"])
            for fields in definition.get("implementations", {}).values():
                for field in fields.values():
                    check_constraints(field)


def extensions(
    value: object, path: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], object]]:
    """Collect extensions at their document paths, including nested schemas."""
    if isinstance(value, list):
        for index, item in enumerate(value):
            yield from extensions(item, (*path, str(index)))
    elif isinstance(value, dict):
        for name, item in value.items():
            location = (*path, name)
            if name.startswith("x-"):
                yield location, item
            yield from extensions(item, location)


@pytest.mark.parametrize("schema", sorted(SERVICES.glob("*/schemas/*/*/*.json")))
def test_manifest_validation(schema: Path, tmp_path: Path) -> None:
    """Use the same declarations as the Nix option evaluation check."""
    contract = declaration_schema(json.loads(schema.read_bytes()))
    Draft7Validator.check_schema(contract)
    validator = Draft7Validator(contract)
    examples = CASES[schema.parents[3].name]
    manifest = tmp_path / "manifest.json"
    for declaration in examples["valid"]:
        validator.validate(declaration)
        manifest.write_text(json.dumps(declaration))
        load_manifest(schema, manifest)
    for declaration in examples["invalid"]:
        assert not validator.is_valid(declaration)
        manifest.write_text(json.dumps(declaration))
        with pytest.raises(ValueError, match=r": (invalid setting|missing )"):
            load_manifest(schema, manifest)


@pytest.mark.parametrize("release", sorted(SERVICES.glob("*/upstream/*/*")))
def test_translate_release(release: Path, tmp_path: Path) -> None:
    application = release.parent
    family = application.parents[1]
    documents = tmp_path / "api"
    main([family.name, str(release), "--discover", "--output", str(documents)])
    files = [path for path in documents.rglob("*") if path.is_file()]
    assert files
    for file in files:
        assert file.name == "openapi.json"
        document = json.loads(file.read_bytes())
        validate(document)
        source = release / file.relative_to(documents)
        upstream = json.loads(source.read_bytes()) if source.is_file() else {}
        actual = dict(extensions(document))
        for path, value in extensions(upstream):
            assert actual.pop(path) == value
        assert {path[-1] for path in actual} <= APINIX_EXTENSIONS

    output = tmp_path / "settings"
    main(
        [
            family.name,
            str(documents),
            "--release",
            release.name,
            "--output",
            str(output),
        ]
    )
    expected = family / "schemas" / application.name / release.name
    assert {file.name for file in output.iterdir()} == {
        file.name for file in expected.glob("*.json")
    }
    for file in output.iterdir():
        assert file.read_bytes() == (expected / file.name).read_bytes()


@pytest.mark.parametrize(
    "document", sorted(SERVICES.glob("*/upstream/**/openapi.json"))
)
def test_openapi_is_independent(document: Path) -> None:
    data = json.loads(document.read_bytes())
    assert data["openapi"]
    assert data["info"]
    assert data["paths"]
    assert not {"resources", "sections"} & data.keys()
