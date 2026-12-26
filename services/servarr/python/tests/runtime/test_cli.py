import json
from pathlib import Path
from typing import Protocol

import pytest
from pytest_httpserver import HTTPServer

from apinix.cli import main
from apinix_http import replace_json, serve_json


class Run(Protocol):
    def __call__(self, declaration: object, *, preview: bool) -> int: ...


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
        name: {
            "path": f"/{name}",
            "write": {"method": "PUT", "path": f"/{name}/{{id}}"},
            "settings": model,
        }
        for name in ("ui", "indexer", "naming")
    }
    resources = {
        "source": {
            "path": "/source",
            "identifier": "id",
            "write": {"method": "PUT", "path": "/source/{id}"},
            "identity": "name",
            "pattern": ".+",
            "settings": model,
            "create": False,
            "update": True,
        },
        "tag": {
            "path": "/tag",
            "insert": {"method": "POST", "path": "/tag"},
            "identity": "label",
            "create": True,
            "update": False,
            "pattern": "[a-z0-9-]+",
            "settings": {"type": "object", "additionalProperties": False},
        },
    }
    schema.write_text(json.dumps({"sections": sections, "resources": resources}))
    manifest = tmp_path / "manifest.json"
    args = [
        "servarr",
        "--url",
        httpserver.url_for("/"),
        "--schema",
        str(schema),
        "--config",
        str(manifest),
        "--api-key-file",
        str(key),
    ]

    def invoke(declaration: object, *, preview: bool) -> int:
        manifest.write_text(json.dumps(declaration))
        return main(["preview" if preview else "apply", *args])

    return invoke


@pytest.mark.parametrize("invalid", [{"enabled": "invalid"}, {"unknown": True}, None])
def test_validate_before_writing(
    run: Run,
    httpserver: HTTPServer,
    capsys: pytest.CaptureFixture[str],
    invalid: object,
) -> None:
    assert (
        run({"settings": {"ui": {"enabled": True}, "indexer": invalid}}, preview=False)
        == 1
    )
    assert "indexer" in capsys.readouterr().err
    assert not httpserver.log


def test_private_reports_and_errors(
    run: Run, httpserver: HTTPServer, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "private"
    declaration = {"resourceFiles": {"source": str(source)}}
    for content in ("tracker: [token", "tracker: {enabled: token}"):
        source.write_text(content)
        assert run(declaration, preview=False) == 1
        assert capsys.readouterr() == (
            "",
            "apinix: Cannot load private collection source\n",
        )
        assert not httpserver.log

    source.write_text("tracker: {enabled: true}")
    row = {"id": 1, "name": "tracker", "enabled": False}
    serve_json(httpserver, "/source", [row])
    assert run(declaration, preview=True) == 0
    assert capsys.readouterr() == ("Would update source (private: 1)\n", "")
    httpserver.expect_request("/source/1", method="PUT").respond_with_data(
        "tracker: token", status=400
    )
    assert run(declaration, preview=False) == 1
    assert capsys.readouterr() == ("", "apinix: Private reconciliation failed\n")


def test_preview(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    for path in ("/ui", "/indexer"):
        httpserver.expect_request(
            path, method="GET", headers={"X-Api-Key": "test-secret"}
        ).respond_with_json({"id": 1, "enabled": False})

    assert (
        run(
            {"settings": {"ui": {"enabled": True}, "indexer": {"enabled": True}}},
            preview=True,
        )
        == 0
    )
    assert capsys.readouterr().out == "Would update ui.enabled, indexer.enabled\n"

    assert (
        run({"settings": {"ui": {"enabled": False}, "naming": {}}}, preview=False) == 0
    )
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

    assert (
        run({"settings": {"ui": {"enabled": True}, "naming": {}}}, preview=False) == 0
    )
    assert {request.path for request, _ in httpserver.log} == {"/ui", "/ui/1"}


def test_unknown_section(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run({"settings": {"host": {}}}, preview=False) == 1
    assert "host" in capsys.readouterr().err


def test_rejected_write(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    httpserver.expect_request("/ui").respond_with_json({"id": 1, "enabled": False})
    httpserver.expect_oneshot_request("/ui/1", method="PUT").respond_with_data(
        status=503
    )
    assert run({"settings": {"ui": {"enabled": True}}}, preview=False) == 1
    error = capsys.readouterr().err
    assert "ui:" in error
    assert "503" in error
    assert "test-secret" not in error


@pytest.mark.parametrize(
    "entries", [{"Mixed": {}}, {"anime": {"label": "other"}}, {"anime": None}]
)
def test_invalid_collection_prevents_all_writes(
    run: Run, httpserver: HTTPServer, entries: object
) -> None:
    declaration = {"settings": {"ui": {"enabled": True}}, "resources": {"tag": entries}}
    assert run(declaration, preview=False) == 1
    assert not httpserver.log


def test_preview_missing_tags(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    httpserver.expect_request("/tag", method="GET").respond_with_json(
        [{"label": "old"}]
    )
    declaration: dict[str, object] = {"resources": {"tag": {"old": {}, "new": {}}}}
    assert run(declaration, preview=True) == 0
    assert capsys.readouterr().out == "Would create tag.new\n"


def test_ambiguous_tag_prevents_writes(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [{"label": "same"}, {"label": "same"}]
    httpserver.expect_request("/tag", method="GET").respond_with_json(rows)
    declaration = {
        "settings": {"ui": {"enabled": True}},
        "resources": {"tag": {"new": {}}},
    }
    assert run(declaration, preview=False) == 1
    assert "ambiguous label" in capsys.readouterr().err


def test_missing_after_creation(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    httpserver.expect_request("/tag", method="GET").respond_with_json([])
    httpserver.expect_request(
        "/tag", method="POST", json={"label": "new"}
    ).respond_with_data(status=201)
    assert run({"resources": {"tag": {"new": {}}}}, preview=False) == 1
    assert "missing after creation" in capsys.readouterr().err


def test_create_then_stop_managing_a_tag(
    run: Run, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    httpserver.expect_oneshot_request("/tag", method="GET").respond_with_json([])
    httpserver.expect_oneshot_request(
        "/tag", method="POST", json={"label": "new"}
    ).respond_with_data(status=201)
    httpserver.expect_request("/tag", method="GET").respond_with_json(
        [{"label": "new"}]
    )

    assert run({"resources": {"tag": {"new": {}}}}, preview=False) == 0
    assert capsys.readouterr().out == "Created tag.new\n"
    assert run({"resources": {"tag": {}}}, preview=False) == 0
    assert capsys.readouterr().out == "No changes\n"


def test_empty_collection_needs_no_requests(run: Run, httpserver: HTTPServer) -> None:
    assert run({"resources": {"tag": {}}}, preview=False) == 0
    assert not httpserver.log


@pytest.fixture
def source(httpserver: HTTPServer) -> dict[str, object]:
    row: dict[str, object] = {"name": "one", "id": 3, "enabled": False, "other": 42}
    serve_json(httpserver, "/source", [row])
    return row


def test_update_existing_resource(
    run: Run, httpserver: HTTPServer, source: dict[str, object]
) -> None:
    httpserver.expect_oneshot_request("/source/3", method="PUT").respond_with_handler(
        replace_json(source)
    )
    declaration = {"resources": {"source": {"one": {"enabled": True}}}}
    assert run(declaration, preview=True) == 0
    assert source["enabled"] is False
    assert run(declaration, preview=False) == 0
    assert source == {"name": "one", "id": 3, "enabled": True, "other": 42}
    assert run(declaration, preview=False) == 0


def test_ignored_collection_write_reports_drift(
    run: Run,
    httpserver: HTTPServer,
    source: dict[str, object],
    capsys: pytest.CaptureFixture[str],
) -> None:
    httpserver.expect_oneshot_request(
        "/source/3", method="PUT", json=source | {"enabled": True}
    ).respond_with_data(status=204)
    declaration = {"resources": {"source": {"one": {"enabled": True}}}}
    assert run(declaration, preview=False) == 1
    assert (
        "source.one: settings differ after update: enabled" in capsys.readouterr().err
    )


def test_update_only_missing(
    run: Run,
    httpserver: HTTPServer,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)

    httpserver.expect_request("/source", method="GET").respond_with_json([])
    declaration = {"resources": {"source": {"one": {"enabled": True}}}}
    assert run(declaration, preview=False) == 1
    assert "cannot be created" in capsys.readouterr().err


def test_startup_with_partially_populated_collection(
    run: Run,
    httpserver: HTTPServer,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)

    path = "/source"
    httpserver.expect_oneshot_request(path, method="GET").respond_with_data(status=503)
    httpserver.expect_oneshot_request(path, method="GET").respond_with_json(
        [{"name": "other"}]
    )
    httpserver.expect_request(path, method="GET").respond_with_json(
        [{"id": 1, "name": "ready", "enabled": True}]
    )
    declaration = {"resources": {"source": {"ready": {"enabled": True}}}}
    assert run(declaration, preview=False) == 0
    assert capsys.readouterr().out == "No changes\n"


def test_failed_later_read_blocks_earlier_write(
    run: Run, httpserver: HTTPServer
) -> None:
    httpserver.expect_request("/ui").respond_with_json({"id": 1, "enabled": False})
    httpserver.expect_request("/indexer").respond_with_data(status=403)
    assert (
        run(
            {"settings": {"ui": {"enabled": True}, "indexer": {"enabled": True}}},
            preview=False,
        )
        == 1
    )
    assert all(request.method == "GET" for request, _ in httpserver.log)
