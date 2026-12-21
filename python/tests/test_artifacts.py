"""Exercise every committed release without a server or discovery program."""

import json
from pathlib import Path

import pytest

from apinix_schema.cli import main

SERVICES = Path(__file__).resolve().parents[2] / "services"


@pytest.mark.parametrize("release", sorted(SERVICES.glob("*/upstream/*/*")))
def test_translate_release(release: Path, tmp_path: Path) -> None:
    application = release.parent
    family = application.parents[1]
    documents = tmp_path / "api"
    main([family.name, str(release), "--discover", "--output", str(documents)])
    files = [path for path in documents.rglob("*") if path.is_file()]
    assert files
    assert all(file.name == "openapi.json" for file in files)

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
