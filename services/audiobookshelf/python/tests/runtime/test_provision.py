"""Check recovery after first-run setup was interrupted."""

from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_audiobookshelf.runtime.provision import setup


def test_interrupted_initialization(httpserver: HTTPServer, tmp_path: Path) -> None:
    database = tmp_path / "database"
    database.touch()
    root = {"username": "owner", "password": "example"}
    httpserver.expect_ordered_request("/status").respond_with_json({"isInit": False})
    httpserver.expect_ordered_request(
        "/init", method="POST", json={"newRoot": root}
    ).respond_with_data("")
    httpserver.expect_ordered_request("/login").respond_with_data("", status=503)
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        with pytest.raises(httpx.HTTPStatusError):
            setup(client, tmp_path, database, "owner", "example")
        assert not (tmp_path / "api-key").exists()

        httpserver.expect_ordered_request("/status").respond_with_json({"isInit": True})
        httpserver.expect_ordered_request(
            "/login", method="POST", json=root
        ).respond_with_json(
            {"user": {"id": "one", "type": "root", "accessToken": "session"}}
        )
        headers = {"Authorization": "Bearer session"}
        httpserver.expect_ordered_request(
            "/api/api-keys", method="GET", headers=headers
        ).respond_with_json({"apiKeys": []})
        httpserver.expect_ordered_request(
            "/api/api-keys", method="POST", headers=headers
        ).respond_with_json({"apiKey": {"apiKey": "private"}})
        setup(client, tmp_path, database, "owner", "example")
        key = tmp_path / "api-key"
        assert key.read_text() == "private"
        key.unlink()

        httpserver.expect_request("/status").respond_with_json({"isInit": True})
        with pytest.raises(ValueError, match="already initialized"):
            setup(client, tmp_path, database, "owner", "example")
