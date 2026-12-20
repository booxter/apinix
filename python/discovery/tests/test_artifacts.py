import json
from pathlib import Path

import pytest

from apinix_discovery.cli import write_artifacts


def test_preserve_document_and_extensions(tmp_path: Path) -> None:
    document = {"openapi": "3.0.4", "x-example": {"μ": [None, False, 2]}}
    artifacts = [("v1/openapi.json", document)]
    write_artifacts(tmp_path / "first", artifacts)
    write_artifacts(tmp_path / "second", artifacts)
    first = tmp_path / "first/v1/openapi.json"
    assert first.read_bytes() == (tmp_path / "second/v1/openapi.json").read_bytes()
    assert json.loads(first.read_bytes()) == document
    with pytest.raises(FileExistsError):
        write_artifacts(tmp_path / "first", artifacts)
