from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_audiobookshelf.runtime.provision import setup


def test_no_takeover(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_request("/status").respond_with_json({"isInit": True})
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="already initialized"),
    ):
        setup(client, tmp_path, "owner", "example")
    assert all(request.method == "GET" for request, _ in httpserver.log)
    assert not (tmp_path / "api-key").exists()


@pytest.mark.parametrize("login_status", [200, 503])
def test_initialize_root(
    httpserver: HTTPServer, tmp_path: Path, login_status: int
) -> None:
    root = {"username": "owner", "password": "example"}
    httpserver.expect_ordered_request("/status").respond_with_json({"isInit": False})
    httpserver.expect_ordered_request(
        "/init", method="POST", json={"newRoot": root}
    ).respond_with_data("")
    login = httpserver.expect_ordered_request("/login", method="POST", json=root)
    key = tmp_path / "api-key"
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        if login_status == 503:
            login.respond_with_data(status=503)
            with pytest.raises(httpx.HTTPStatusError):
                setup(client, tmp_path, "owner", "example")
            # Initialization succeeded even though the key was never issued.
            httpserver.expect_ordered_request(
                "/status", method="GET"
            ).respond_with_json({"isInit": True})
            with pytest.raises(ValueError, match="already initialized"):
                setup(client, tmp_path, "owner", "example")
            httpserver.check_assertions()
            assert not key.exists()
            return

        login.respond_with_json(
            {
                "user": {
                    "id": "one",
                    "username": "owner",
                    "type": "root",
                    "accessToken": "session",
                }
            }
        )
        headers = {"Authorization": "Bearer session"}
        httpserver.expect_ordered_request(
            "/api/api-keys", method="GET", headers=headers
        ).respond_with_json({"apiKeys": []})
        httpserver.expect_ordered_request(
            "/api/api-keys", method="POST", headers=headers
        ).respond_with_json({"apiKey": {"apiKey": "private"}})
        setup(client, tmp_path, "owner", "example")
    assert key.read_text() == "private"
