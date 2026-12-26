import shutil
import sys
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix_discovery.process import running
from apinix_discovery.server import Server
from apinix_servarr.discovery import capture, templates
from apinix_servarr.discovery.server import serve


def test_authenticated_templates(httpserver: HTTPServer) -> None:
    headers = {"X-Api-Key": "test-key"}
    path = "/api/v1/notification/schema"
    httpserver.expect_request(path, headers=headers).respond_with_json(
        [{"name": "Webhook"}]
    )
    paths = {
        path: {"get": {}},
        "/api/v1/elsewhere": {"get": {}},
        "/api/v2/notification/schema": {"get": {}},
        "/api/v1/action/schema": {"post": {}},
    }
    server = Server(httpserver.port, headers)
    assert templates(server, {"paths": paths}, 1) == {path: [{"name": "Webhook"}]}
    with pytest.raises(TypeError, match="paths"):
        templates(server, {"paths": []}, 1)


def test_capture_profile_languages(httpserver: HTTPServer) -> None:
    server = Server(httpserver.port)
    profile = "/api/v3/qualityprofile/schema"
    languages = "/api/v3/language"
    paths = {profile: {"get": {}}, languages: {"get": {}}}
    document: dict[str, object] = {"paths": paths}
    original = {"id": -2, "name": "Original"}
    choices = [original, {"id": 32, "name": "Ukrainian"}]
    httpserver.expect_oneshot_request(profile).respond_with_json({"language": original})
    httpserver.expect_request(languages).respond_with_json(choices)
    assert dict(capture(server, document, 3))["v3/languages.json"] == choices

    # Sonarr exposes the same route but its quality profiles have no language.
    httpserver.expect_request(profile).respond_with_json({"items": []})
    assert "v3/languages.json" not in dict(capture(server, document, 3))


def test_reject_reflected_credentials(httpserver: HTTPServer) -> None:
    server = Server(httpserver.port, {"X-Api-Key": "test-key"})
    httpserver.expect_request("/schema").respond_with_json({"reflected": "test-key"})
    with pytest.raises(ValueError, match="discovery credentials") as failure:
        server.get("/schema")
    assert "test-key" not in str(failure.value)


def test_wait_for_ready_server(httpserver: HTTPServer) -> None:
    server = Server(httpserver.port)
    httpserver.expect_oneshot_request("/ping").respond_with_data(status=503)
    httpserver.expect_request("/ping").respond_with_data("ready")
    httpserver.expect_request("/private").respond_with_data(status=401)
    with running([sys.executable, "-c", "import time; time.sleep(30)"]) as process:
        assert server.wait(process, "/ping") == b"ready"
        with pytest.raises(RuntimeError, match="HTTP 401"):
            server.get("/private")


def test_unexpected_exit() -> None:
    executable = shutil.which("false")
    assert executable
    with (
        pytest.raises(RuntimeError, match="exited during startup"),
        serve(Path(executable)),
    ):
        pytest.fail("Expected startup failure")
