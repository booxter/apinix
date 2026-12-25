import sys
from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_jellyfin.runtime.provision import main, setup, wait_ready


def test_local_setup_reports_empty_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["apinix-jellyfin-provision", "admin", "jellyfin"])
    monkeypatch.setenv("STATE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    (tmp_path / "password").write_text("\n")

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 1
    assert (
        "Jellyfin setup failed: Empty administrator password" in capsys.readouterr().err
    )


def test_no_takeover_of_existing_server(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_request("/System/Info/Public").respond_with_json(
        {"StartupWizardCompleted": True, "Id": "server"}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="already initialized"),
    ):
        setup(client, "admin", "password", tmp_path)
    assert all(request.method == "GET" for request, _ in httpserver.log)
    assert not (tmp_path / "api-key").exists()


def test_rejected_wizard_does_not_log_in(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    httpserver.expect_request("/System/Info/Public").respond_with_json(
        {"StartupWizardCompleted": False}
    )
    httpserver.expect_request("/Startup/FirstUser").respond_with_json(
        {"Name": "default"}
    )
    httpserver.expect_request("/Startup/User", method="POST").respond_with_data(
        status=403
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(httpx.HTTPStatusError, match="403"),
    ):
        setup(client, "admin", "password", tmp_path)
    assert not (tmp_path / "api-key").exists()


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
    httpserver.expect_request("/Auth/Keys", method="POST").respond_with_data(status=204)
    httpserver.expect_request("/Auth/Keys", method="GET").respond_with_json(
        {"Items": [{"AppName": "Apinix", "AccessToken": "created"}]}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        wait_ready(client)
        setup(client, "admin", "password", tmp_path)
    assert (tmp_path / "api-key").read_text() == "created"
