import json
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.cli import main


def test_preview_and_validation(
    httpserver: HTTPServer, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    key = tmp_path / "key"
    key.write_text("test-secret\n")
    schema = tmp_path / "schema.json"
    model = {"type": "object", "properties": {"enabled": {"type": "boolean"}}}
    schema.write_text(json.dumps({"path": "/settings", "settings": model}))
    manifest = tmp_path / "manifest.json"
    args = [
        "--url",
        httpserver.url_for("/"),
        "--schema",
        str(schema),
        "--manifest",
        str(manifest),
        "--api-key-file",
        str(key),
    ]

    manifest.write_text(json.dumps({"enabled": "invalid"}))
    assert main(args) == 1
    assert "schema" in capsys.readouterr().err

    httpserver.expect_request(
        "/settings", method="GET", headers={"X-Api-Key": "test-secret"}
    ).respond_with_json({"id": 1, "enabled": False})
    manifest.write_text(json.dumps({"enabled": True}))
    assert main([*args, "--preview"]) == 0
    assert capsys.readouterr().out == "Would update enabled\n"

    manifest.write_text(json.dumps({"enabled": False}))
    assert main(args) == 0
    assert capsys.readouterr().out == "No changes\n"
