from pathlib import Path

import pytest

from apinix.declaration import read_config
from apinix.json_schema import declaration_schema
from apinix.report import Report


@pytest.mark.parametrize("text", ["a: 1\na: 2", "42: abc", "x: !unknown secret"])
def test_invalid_yaml(tmp_path: Path, text: str) -> None:
    path = tmp_path / "manifest.yaml"
    path.write_text(text)
    with pytest.raises(ValueError, match=r"YAML|string keys"):
        read_config(path)


def test_yaml(tmp_path: Path) -> None:
    path = tmp_path / "manifest.yml"
    path.write_text("yes: [false, 0, 'on']")
    assert read_config(path) == {"yes": [False, 0, "on"]}


@pytest.mark.parametrize(
    ("suffix", "number"),
    [
        ("json", "1e999"),
        ("json", "NaN"),
        ("json", "Infinity"),
        ("json", "-Infinity"),
        ("yaml", "1e999"),
        ("yaml", ".nan"),
        ("yaml", ".inf"),
        ("yaml", "-.inf"),
    ],
)
def test_nonfinite_number(tmp_path: Path, suffix: str, number: str) -> None:
    path = tmp_path / f"manifest.{suffix}"
    path.write_text(f'{{"values": [{number}]}}')
    with pytest.raises(ValueError, match="finite"):
        read_config(path)


def test_duplicate_json(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError, match="Duplicate"):
        read_config(path)


def test_schema_preserves_property_names_and_example_data() -> None:
    example = {"wire": "audio", "nullable": False}
    field = {
        "type": "object",
        "wire": "internal",
        "example": example,
        "default": example,
    }
    section = {
        "path": "/ui",
        "write": {"method": "PUT", "path": "/ui"},
        "settings": {"type": "object", "properties": {"wire": field}},
    }
    schema = declaration_schema({"sections": {"ui": section}, "resources": {}})
    properties = schema["properties"]
    assert isinstance(properties, dict)
    ui = properties["settings"]["properties"]["ui"]
    assert ui["properties"]["wire"] == {
        "type": "object",
        "examples": [example],
        "default": example,
    }


def test_summary() -> None:
    report = Report(["ui"], ["tag.family"])
    assert report.render(preview=True, machine=False) == (
        "Would update ui\nWould create tag.family"
    )
