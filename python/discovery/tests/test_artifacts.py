import json
from pathlib import Path

import pytest

from apinix_discovery import openapi
from apinix_discovery.cli import write_artifacts


def test_preserve_document_and_extensions(tmp_path: Path) -> None:
    document = {
        "openapi": "3.0.4",
        "info": {},
        "paths": {},
        "x-example": {"μ": [None, False, 2]},
    }
    artifacts = [("v1/openapi.json", openapi(json.dumps(document).encode()))]
    write_artifacts(tmp_path / "first", artifacts)
    write_artifacts(tmp_path / "second", artifacts)
    first = tmp_path / "first/v1/openapi.json"
    assert first.read_bytes() == (tmp_path / "second/v1/openapi.json").read_bytes()
    assert json.loads(first.read_bytes()) == document
    with pytest.raises(FileExistsError):
        write_artifacts(tmp_path / "first", artifacts)


@pytest.mark.parametrize("key", ["sections", "resources"])
def test_reject_translated_documents(key: str) -> None:
    document = {"openapi": "3.0.4", "info": {}, "paths": {}, key: {}}
    with pytest.raises(ValueError, match="Apinix metadata"):
        openapi(json.dumps(document).encode())
    with pytest.raises(ValueError, match="OpenAPI"):
        openapi(b"{}")
