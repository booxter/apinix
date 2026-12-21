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
    pins = json.loads((SERVICES.parent / "nix/releases.json").read_bytes())
    pin = pins[application.name][release.name]
    args = [family.name, str(release), "--output", str(tmp_path)]
    if "implementation" in pin:
        args.extend(["--implementation", pin["implementation"]])
    main(args)
    expected = family / "schemas" / application.name / release.name
    assert {file.name for file in tmp_path.iterdir()} == {
        file.name for file in expected.glob("*.json")
    }
    for file in tmp_path.iterdir():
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
