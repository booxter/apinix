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


def test_private_email_settings(
    tmp_path: Path, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "devices"
    config = tmp_path / "settings.json"
    config.write_text(
        json.dumps({"settingsFiles": {"email": {"ereaderDevices": str(source)}}})
    )
    args = ["audiobookshelf", "--config", str(config)]
    assert main(["validate", *args, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["skippedSettingsFiles"] == [
        "email.ereaderDevices"
    ]

    key = tmp_path / "key"
    key.write_text("test.e30.signature")
    args.extend(
        [
            "--url",
            httpserver.url_for("/"),
            "--api-key-file",
            str(key),
            "--state-dir",
            str(tmp_path),
        ]
    )
    private = "private-reader@example.org"
    source.write_text(f"- email: {private}\n  availabilityOption: specificUsers")
    assert main(["apply", *args]) == 1
    output = capsys.readouterr()
    assert "Cannot load private settings" in output.err
    assert private not in output.out + output.err

    device = {
        "name": "Reader",
        "email": private,
        "availabilityOption": "adminOrUp",
        "users": [],
    }
    source.write_text(json.dumps([device]))
    path = "/api/emails/settings"
    httpserver.expect_request(path, method="GET").respond_with_json(
        {"settings": {"ereaderDevices": []}}
    )
    assert main(["preview", *args, "--json"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["updated"] == ["email.ereaderDevices"]
    assert private not in output.out + output.err

    httpserver.expect_oneshot_request(
        path, method="PATCH", json={"ereaderDevices": [device]}
    ).respond_with_data(private, status=400)
    assert main(["apply", *args]) == 1
    output = capsys.readouterr()
    assert "Private reconciliation failed" in output.err
    assert private not in output.out + output.err
    httpserver.check_assertions()


def test_retry_masked_update_after_failed_readback(
    tmp_path: Path, httpserver: HTTPServer
) -> None:
    key = tmp_path / "key"
    key.write_text("test-key")
    password = tmp_path / "password"
    password.write_text("rotated")
    state = tmp_path / "credentials.json"
    previous = '{"existing": "digest"}'
    state.write_text(previous)
    config = tmp_path / "radarr.json"
    client = {
        "implementation": "QBittorrent",
        "secretFiles": {"password": str(password)},
    }
    config.write_text(json.dumps({"resources": {"downloadclient": {"local": client}}}))
    args = [
        "radarr",
        "--config",
        str(config),
        "--url",
        httpserver.url_for("/"),
        "--api-key-file",
        str(key),
        "--state-dir",
        str(tmp_path),
    ]
    path = "/api/v3/downloadclient"
    row = {"id": 1, "name": "local", "implementation": "QBittorrent", "priority": 42}
    masked = row | {"fields": [{"name": "password", "value": "*****"}]}
    update = row | {"fields": [{"name": "password", "value": "rotated"}]}

    httpserver.expect_ordered_request(path, method="GET").respond_with_json([masked])
    assert main(["preview", *args, "--check"]) == 3
    assert state.read_text() == previous

    def expect_rotation(status: int) -> None:
        httpserver.expect_ordered_request(path, method="GET").respond_with_json(
            [masked]
        )
        httpserver.expect_ordered_request(
            path + "/1", method="PUT", json=update
        ).respond_with_data(status=204)
        httpserver.expect_ordered_request(path, method="GET").respond_with_json(
            [masked], status=status
        )

    expect_rotation(500)
    assert main(["apply", *args]) == 1
    assert state.read_text() == previous
    expect_rotation(200)
    assert main(["apply", *args]) == 0
    assert "rotated" not in state.read_text()

    httpserver.expect_request(path, method="GET").respond_with_json([masked])
    assert main(["apply", *args]) == 0
    httpserver.check_assertions()


def test_restart_requires_a_local_supervisor(
    tmp_path: Path, httpserver: HTTPServer, capsys: pytest.CaptureFixture[str]
) -> None:
    plugin = "a" * 32
    source = tmp_path / "plugins.json"
    source.write_text(json.dumps({plugin: {"enabled": True}}))
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"resourceFiles": {"plugins": str(source)}}))
    key = tmp_path / "key"
    key.write_text("test-key")
    args = [
        "apply",
        "jellyfin",
        "--config",
        str(config),
        "--url",
        httpserver.url_for("/"),
        "--api-key-file",
        str(key),
        "--state-dir",
        str(tmp_path),
    ]
    httpserver.expect_request("/Plugins").respond_with_json(
        [{"Id": plugin, "Status": "Restart"}]
    )
    assert main(args) == 1
    error = capsys.readouterr().err
    assert "Restart" in error
    assert plugin not in error

    marker = tmp_path / "resume"
    assert main([*args, "--restart-marker", str(marker)]) == 0
    assert marker.exists()


def test_provision(tmp_path: Path, httpserver: HTTPServer) -> None:
    password = tmp_path / "password"
    password.write_text("private")
    state = tmp_path / "state"
    args = [
        "provision",
        "jellyfin",
        "--administrator",
        "owner",
        "--url",
        httpserver.url_for("/"),
        "--state-dir",
        str(state),
        "--password-file",
        str(password),
    ]
    httpserver.expect_request("/health").respond_with_data("Healthy")
    httpserver.expect_request("/System/Info/Public").respond_with_json(
        {"Id": "local", "StartupWizardCompleted": False}
    )
    httpserver.expect_request("/Startup/FirstUser").respond_with_json({})
    httpserver.expect_request("/Startup/User", method="POST").respond_with_json({})
    httpserver.expect_request(
        "/Users/AuthenticateByName", method="POST"
    ).respond_with_json({"AccessToken": "session"})
    httpserver.expect_request("/Startup/Complete", method="POST").respond_with_json({})
    httpserver.expect_request("/Auth/Keys", method="POST").respond_with_data(status=204)
    httpserver.expect_request("/Auth/Keys", method="GET").respond_with_json(
        {"Items": [{"AppName": "Apinix", "AccessToken": "saved"}]}
    )
    assert main(args) == 0
    assert (state / "api-key").read_text() == "saved"
    assert main(args) == 1
