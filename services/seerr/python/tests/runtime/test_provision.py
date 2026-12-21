import json
from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_seerr.runtime.provision import JellyfinAccount, connection, setup


@pytest.fixture
def config(tmp_path: Path) -> Path:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"clientId": "local", "main": {"apiKey": "key"}}))
    return path


@pytest.mark.parametrize("initialized", [False, True])
def test_resume_after_login(
    httpserver: HTTPServer, config: Path, tmp_path: Path, *, initialized: bool
) -> None:
    (tmp_path / "pending").write_text("local")
    public = {
        "initialized": initialized,
        "plexClientIdentifier": "local",
        "mediaServerType": 2,
    }
    httpserver.expect_ordered_request("/settings/public").respond_with_json(public)
    httpserver.expect_ordered_request(
        "/auth/me", headers={"X-Api-Key": "key"}
    ).respond_with_json({"id": 1, "jellyfinUsername": "owner"})
    if not initialized:
        httpserver.expect_ordered_request(
            "/settings/initialize", method="POST"
        ).respond_with_json({})
    httpserver.expect_ordered_request("/settings/public").respond_with_json(
        public | {"initialized": True}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        setup(
            client,
            config,
            tmp_path,
            JellyfinAccount("owner", "http://localhost:8096", "password"),
        )
    key = tmp_path / "api-key"
    assert key.read_text() == "key"
    assert key.stat().st_mode & 0o077 == 0
    assert not (tmp_path / "pending").exists()


@pytest.mark.parametrize(
    ("server", "error"), [("local", "already initialized"), ("other", "does not match")]
)
def test_no_takeover(
    httpserver: HTTPServer, config: Path, tmp_path: Path, server: str, error: str
) -> None:
    httpserver.expect_request("/settings/public").respond_with_json(
        {"initialized": True, "plexClientIdentifier": server, "mediaServerType": 2}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match=error),
    ):
        setup(
            client,
            config,
            tmp_path,
            JellyfinAccount("owner", "http://localhost:8096", "password"),
        )
    assert not (tmp_path / "api-key").exists()
    assert not (tmp_path / "pending").exists()


def test_jellyfin_url() -> None:
    assert connection("https://media.example.org/jellyfin/") == {
        "hostname": "media.example.org",
        "urlBase": "/jellyfin",
        "useSsl": True,
        "port": 443,
    }
    with pytest.raises(ValueError, match="HTTPS"):
        connection("http://media.example.org")
