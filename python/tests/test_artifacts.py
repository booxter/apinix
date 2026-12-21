"""Exercise every committed release without a server or discovery program."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from openapi_spec_validator import validate

from apinix.manifest import load_manifest
from apinix_schema.cli import main

SERVICES = Path(__file__).resolve().parents[2] / "services"
CASES = json.loads((SERVICES.parent / "lib/tests/validation.json").read_bytes())

# Each exception needs a rationale and consumer in ARCHITECTURE.md.
APINIX_EXTENSIONS = {"x-apinix-source"}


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
    examples = CASES[schema.parents[3].name]
    manifest = tmp_path / "manifest.json"
    for declaration in examples["valid"]:
        manifest.write_text(json.dumps(declaration))
        load_manifest(schema, manifest)
    for declaration in examples["invalid"]:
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
