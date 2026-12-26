"""Exercise every committed release without a server or discovery program."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from openapi_spec_validator import validate

from apinix_schema.cli import main
from apinix_schema.components import Schema, mapping

SERVICES = Path(__file__).resolve().parents[2] / "services"

# Each exception needs a rationale and consumer in SCHEMA.md.
APINIX_EXTENSIONS = {
    "x-apinix-source",
    "x-apinix-named-ids",
    "x-apinix-named-flags",
    "x-apinix-release",
    "x-apinix-availability",
}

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
    "dynamicChoices",
    "namedIds",
    "allowOtherIds",
    "namedFlags",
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
    assert condition.keys() in (
        {"properties"},
        {"required"},
        {"properties", "required"},
    )
    for selector in mapping(condition.get("properties", {})).values():
        assert mapping(selector).keys() == {"const"}
    positive = mapping(field["then"])
    assert positive.keys() <= {"oneOf", "properties", "not"}
    if "not" in positive:
        assert mapping(positive["not"]).keys() == {"required"}
    choices = positive.get("oneOf", [])
    assert isinstance(choices, list)
    for choice in choices:
        assert mapping(choice).keys() == {"required"}
    for rule in mapping(positive.get("properties", {})).values():
        assert mapping(rule).keys() <= {"minItems", "const"}
    if "else" in field:
        negative = mapping(field["else"])
        assert negative.keys() == {"not"}
        assert mapping(negative["not"]).keys() == {"required"}


def check_constraints(field: Schema) -> None:
    unknown = field.keys() - OPTION_TYPES - MERGED_CHECKS - RUNTIME_ONLY - ANNOTATIONS
    assert not unknown, f"Unclassified settings constraints: {sorted(unknown)}"
    # These selectors replace the ordinary scalar type in the module.
    if field.keys() & {"enum", "selectOptions"}:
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
            for fields in definition.get("fieldsByImplementation", {}).values():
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
        assert document["x-apinix-release"] == {
            "service": application.name,
            "packageVersion": release.name,
            "apiVersion": None
            if file.parent == documents
            else int(file.parent.name[1:]),
        }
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
