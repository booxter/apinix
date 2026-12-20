import json
from pathlib import Path

import pytest

UPSTREAM = Path(__file__).resolve().parents[1] / "upstream"


def check_public(value: object) -> None:
    if isinstance(value, list):
        for item in value:
            check_public(item)
    if isinstance(value, dict):
        private = (
            value.get("privacy", "normal") != "normal"
            or value.get("type") == "password"
        )
        if private and "value" in value:
            pytest.fail("Private template field has a stored value")
        assert not {"secretFiles", "secretFor", "templateSelector"} & value.keys()
        for child in value.values():
            check_public(child)


@pytest.mark.parametrize("source", sorted(UPSTREAM.glob("*/*/*/templates.json")))
def test_public_templates(source: Path) -> None:
    document = json.loads(source.with_name("openapi.json").read_bytes())
    templates = json.loads(source.read_bytes())
    assert templates.keys() == {
        path
        for path, route in document["paths"].items()
        if path.endswith("/schema") and "get" in route
    }
    check_public(templates)
