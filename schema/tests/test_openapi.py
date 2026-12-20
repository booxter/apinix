import json
from pathlib import Path

import pytest

from apinix_schema.cli import main


def document() -> dict[str, object]:
    settings = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "status": {"type": "string", "readOnly": True},
            "label": {"type": "string", "nullable": True},
            "mode": {"$ref": "#/components/schemas/Mode"},
            "count": {"type": "integer", "format": "int32", "minimum": 0},
        },
    }
    models = {"Settings": settings, "Mode": {"type": "string", "enum": ["a", "b"]}}
    request = {"schema": {"$ref": "#/components/schemas/Settings"}}
    return {
        "openapi": "3.0.4",
        "info": {"title": "Test", "version": "1"},
        "components": {"schemas": models},
        "paths": {
            "/settings": {"get": {"responses": {}}},
            "/settings/{id}": {
                "put": {
                    "requestBody": {"content": {"application/json": request}},
                    "responses": {},
                }
            },
        },
    }


def test_partial_settings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "api.json"
    source.write_text(json.dumps(document()))
    main([str(source), "--version", "1", "--path", "/settings", "--exclude", "id"])
    result = json.loads(capsys.readouterr().out)
    assert result["settings"]["properties"] == {
        "label": {"type": "string"},
        "mode": {"type": "string", "enum": ["a", "b"]},
        "count": {
            "type": "integer",
            "format": "int32",
            "minimum": 0,
            "maximum": 2147483647,
        },
    }


@pytest.mark.parametrize("missing", ["/settings", "/settings/{id}"])
def test_missing_route(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    api = document()
    paths = api["paths"]
    assert isinstance(paths, dict)
    del paths[missing]
    source = tmp_path / "api.json"
    source.write_text(json.dumps(api))
    with pytest.raises(SystemExit) as error:
        main([str(source), "--version", "1", "--path", "/settings"])
    assert error.value.code != 0
    assert missing in capsys.readouterr().err
