from pathlib import Path

import pytest

from apinix.declaration import read_config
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


def test_duplicate_json(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError, match="Duplicate"):
        read_config(path)


def test_summary() -> None:
    report = Report(["ui"], ["tag.family"])
    assert report.render(preview=True, machine=False) == (
        "Would update ui\nWould create tag.family"
    )
