import json
from collections.abc import Callable
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.cli import main

type Run = Callable[[object, bool], int]


@pytest.fixture
def run(httpserver: HTTPServer, tmp_path: Path) -> Run:
    key = tmp_path / "key"
    key.write_text("test-secret\n")
    schema = tmp_path / "schema.json"
    model = {
        "type": "object",
        "properties": {"enabled": {"type": "boolean"}},
        "additionalProperties": False,
    }
    sections = {
        name: {"path": f"/{name}", "settings": model}
        for name in ("ui", "indexer", "naming")
    }
    schema.write_text(json.dumps({"sections": sections}))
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

    def invoke(settings: object, preview: bool) -> int:
        manifest.write_text(json.dumps(settings))
        return main([*args, "--preview"] if preview else args)

    return invoke


@pytest.mark.parametrize("invalid", [{"enabled": "invalid"}, {"unknown": True}, None])
def test_validate_before_writing(
    run: Run,
    httpserver: HTTPServer,
    capsys: pytest.CaptureFixture[str],
    invalid: object,
) -> None:
    assert run({"ui": {"enabled": True}, "indexer": invalid}, False) == 1
    assert "indexer" in capsys.readouterr().err
    assert not httpserver.log


def test_preview(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    for path in ("/ui", "/indexer"):
        httpserver.expect_request(
            path, method="GET", headers={"X-Api-Key": "test-secret"}
        ).respond_with_json({"id": 1, "enabled": False})

    assert run({"ui": {"enabled": True}, "indexer": {"enabled": True}}, True) == 0
    assert capsys.readouterr().out == "Would update ui.enabled, indexer.enabled\n"

    assert run({"ui": {"enabled": False}, "naming": {}}, False) == 0
    assert capsys.readouterr().out == "No changes\n"


def test_apply_leaves_undeclared_sections_untouched(
    run: Run, httpserver: HTTPServer
) -> None:
    before = {"id": 1, "enabled": False}
    after = {"id": 1, "enabled": True}
    httpserver.expect_oneshot_request("/ui", method="GET").respond_with_json(before)
    httpserver.expect_request("/ui/1", method="PUT", json=after).respond_with_json(
        after
    )
    httpserver.expect_request("/ui", method="GET").respond_with_json(after)

    assert run({"ui": {"enabled": True}, "naming": {}}, False) == 0
    assert {request.path for request, _ in httpserver.log} == {"/ui", "/ui/1"}


def test_unknown_section(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run({"host": {}}, False) == 1
    assert "host" in capsys.readouterr().err


def test_rejected_write(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    httpserver.expect_request("/ui").respond_with_json({"id": 1, "enabled": False})
    httpserver.expect_request("/ui/1", method="PUT").respond_with_data(status=403)
    assert run({"ui": {"enabled": True}}, False) == 1
    error = capsys.readouterr().err
    assert "ui:" in error
    assert "test-secret" not in error
