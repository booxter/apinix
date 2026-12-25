from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_jellyfin.runtime.provision import setup, wait_ready


def test_no_takeover_of_existing_server(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_request("/System/Info/Public").respond_with_json(
        {"StartupWizardCompleted": True, "Id": "server"}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        with pytest.raises(ValueError, match="already initialized"):
            setup(client, "admin", "password", tmp_path)
        (tmp_path / "pending").write_text("another")
        with pytest.raises(ValueError, match="changed"):
            setup(client, "admin", "password", tmp_path)
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_resume_after_key_created(httpserver: HTTPServer, tmp_path: Path) -> None:
    (tmp_path / "pending").write_text("server")
    httpserver.expect_request("/System/Info/Public").respond_with_json(
        {"StartupWizardCompleted": True, "Id": "server"}
    )
    httpserver.expect_request(
        "/Users/AuthenticateByName", method="POST"
    ).respond_with_json({"AccessToken": "session"})
    httpserver.expect_request("/Auth/Keys", method="GET").respond_with_json(
        {"Items": [{"AppName": "Apinix", "AccessToken": "existing"}]}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        setup(client, "admin", "password", tmp_path)
    key = tmp_path / "api-key"
    assert key.read_text() == "existing"
    assert key.stat().st_mode & 0o077 == 0


def test_wait_for_main_api_and_provision(
    httpserver: HTTPServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("apinix_jellyfin.runtime.provision.sleep", lambda _: None)

    httpserver.expect_ordered_request("/health").respond_with_data("Degraded")
    httpserver.expect_ordered_request("/health").respond_with_data("Healthy")
    httpserver.expect_ordered_request("/System/Info/Public").respond_with_json(
        {"StartupWizardCompleted": False, "Id": "server"}
    )
    httpserver.expect_request("/Startup/FirstUser").respond_with_json(
        {"Name": "default"}
    )
    httpserver.expect_request(
        "/Startup/User", json={"Name": "admin", "Password": "password"}
    ).respond_with_data(status=204)
    httpserver.expect_request("/Users/AuthenticateByName").respond_with_json(
        {"AccessToken": "session"}
    )
    httpserver.expect_request("/Startup/Complete").respond_with_data(status=204)
    httpserver.expect_oneshot_request("/Auth/Keys", method="GET").respond_with_json(
        {"Items": []}
    )
    httpserver.expect_request("/Auth/Keys", method="POST").respond_with_data(status=204)
    httpserver.expect_request("/Auth/Keys", method="GET").respond_with_json(
        {"Items": [{"AppName": "Apinix", "AccessToken": "created"}]}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        wait_ready(client)
        setup(client, "admin", "password", tmp_path)
    assert (tmp_path / "api-key").read_text() == "created"
