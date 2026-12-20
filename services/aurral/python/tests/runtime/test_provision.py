from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_aurral.runtime.provision import setup


def test_no_takeover(httpserver: HTTPServer, tmp_path: Path) -> None:
    database = tmp_path / "aurral.db"
    database.touch()
    httpserver.expect_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": False}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="already initialized"),
    ):
        setup(client, tmp_path, "owner", database, "unused")
    assert not (tmp_path / "api-key").exists()


def test_interrupted_setup(httpserver: HTTPServer, tmp_path: Path) -> None:
    database = tmp_path / "aurral.db"
    database.touch()
    httpserver.expect_ordered_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": True}
    )
    httpserver.expect_ordered_request("/onboarding/complete").respond_with_json(
        {"token": None}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        with pytest.raises(ValueError, match="session"):
            setup(client, tmp_path, "owner", database, "initial")
        assert not (tmp_path / "api-key").exists()
        httpserver.expect_request("/health/bootstrap").respond_with_json(
            {"onboardingRequired": False}
        )
        httpserver.expect_request(
            "/auth/login", json={"username": "owner", "password": "initial"}
        ).respond_with_json({"token": "session"})
        auth = {"Authorization": "Bearer session"}
        httpserver.expect_request("/auth/me", headers=auth).respond_with_json(
            {"user": {"role": "admin", "username": "owner"}}
        )
        httpserver.expect_request("/auth/api-key", headers=auth).respond_with_json(
            {"apiKey": "new-key"}
        )
        httpserver.expect_request("/auth/logout").respond_with_json({})
        setup(client, tmp_path, "owner", database, "initial")
    assert (tmp_path / "api-key").read_text() == "new-key"
