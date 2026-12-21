import json
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.cli import main


def test_catalog(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list-services", "--json"]) == 0
    assert "radarr" in json.loads(capsys.readouterr().out)
    assert main(["list-versions", "radarr", "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["packageVersion"] in info["releases"]
    assert main(["schema", "radarr"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert "ui" in schema["properties"]["settings"]["properties"]


def test_standalone(tmp_path: Path, httpserver: HTTPServer) -> None:
    config = tmp_path / "radarr.yaml"
    config.write_text("settings:\n  ui:\n    showRelativeDates: false\n")
    args = ["radarr", "--config", str(config)]
    assert main(["validate", *args]) == 0
    key = tmp_path / "key"
    key.write_text("test-key")
    args.extend(["--url", httpserver.url_for("/"), "--api-key-file", str(key)])
    state = tmp_path / "state"
    args.extend(["--state-dir", str(state), "--detect-version"])
    httpserver.expect_request("/api/v3/system/status").respond_with_json(
        {"version": "999.0"}
    )
    assert main(["preview", *args, "--strict"]) == 1
    path = "/api/v3/config/ui"
    for command in ("preview", "apply"):
        httpserver.expect_oneshot_request(path, method="GET").respond_with_json(
            {"id": 1, "showRelativeDates": True}
        )
        if command == "preview":
            assert main([command, *args, "--check"]) == 3
            assert not state.exists()
        else:
            httpserver.expect_oneshot_request(
                path + "/1", method="PUT"
            ).respond_with_json({"id": 1, "showRelativeDates": False})
            httpserver.expect_request(path, method="GET").respond_with_json(
                {"id": 1, "showRelativeDates": False}
            )
            assert main([command, *args]) == 0
            assert main(["preview", *args, "--check"]) == 0
    httpserver.check_assertions()
