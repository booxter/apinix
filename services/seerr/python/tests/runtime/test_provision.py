from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_seerr.runtime.provision import JellyfinAccount, connection, setup

ACCOUNT = JellyfinAccount("owner", "http://localhost:8096", "password")


@pytest.mark.parametrize("owner", ["owner", "other"])
def test_provision_owner(httpserver: HTTPServer, tmp_path: Path, owner: str) -> None:
    httpserver.expect_ordered_request("/settings/public").respond_with_json(
        {"initialized": False, "mediaServerType": 4}
    )
    httpserver.expect_ordered_request(
        "/auth/jellyfin",
        method="POST",
        json={
            "username": "owner",
            "password": "password",
            "serverType": 2,
            **connection(ACCOUNT.address),
        },
    ).respond_with_json({"id": 1}, headers={"Set-Cookie": "session=test; Path=/"})
    httpserver.expect_ordered_request(
        "/settings/main", headers={"Cookie": "session=test"}
    ).respond_with_json({"apiKey": "key"})
    httpserver.expect_ordered_request(
        "/auth/me", headers={"X-Api-Key": "key"}
    ).respond_with_json({"id": 1, "jellyfinUsername": owner})
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        if owner != ACCOUNT.name:
            with pytest.raises(ValueError, match="Unexpected Seerr owner"):
                setup(client, tmp_path, ACCOUNT)
            assert not (tmp_path / "api-key").exists()
            return

        httpserver.expect_ordered_request(
            "/settings/initialize", method="POST"
        ).respond_with_json({})
        httpserver.expect_ordered_request("/settings/public").respond_with_json(
            {"initialized": True, "mediaServerType": 2}
        )
        setup(client, tmp_path, ACCOUNT)
    assert all(
        "Cookie" not in req.headers
        for req, _ in httpserver.log
        if req.path == "/auth/me"
    )
    key = tmp_path / "api-key"
    assert key.read_text() == "key"
    assert key.stat().st_mode & 0o077 == 0


@pytest.mark.parametrize(
    ("initialized", "error"), [(True, "already initialized"), (False, "media server")]
)
def test_no_takeover(
    httpserver: HTTPServer, tmp_path: Path, *, initialized: bool, error: str
) -> None:
    httpserver.expect_request("/settings/public").respond_with_json(
        {"initialized": initialized, "mediaServerType": 2}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match=error),
    ):
        setup(client, tmp_path, ACCOUNT)
    assert all(request.method == "GET" for request, _ in httpserver.log)
    assert not (tmp_path / "api-key").exists()


def test_jellyfin_url() -> None:
    assert connection("https://media.example.org/jellyfin/") == {
        "hostname": "media.example.org",
        "urlBase": "/jellyfin",
        "useSsl": True,
        "port": 443,
    }
    with pytest.raises(ValueError, match="HTTPS"):
        connection("http://media.example.org")
