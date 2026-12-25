from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix_aurral.runtime.provision import setup


def test_no_takeover(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": False}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="already initialized"),
    ):
        setup(client, tmp_path, "owner", "unused")
    assert all(request.method == "GET" for request, _ in httpserver.log)
    assert not (tmp_path / "api-key").exists()


def test_missing_session(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": True}
    )
    httpserver.expect_request("/onboarding/complete").respond_with_json({"token": None})
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="session"),
    ):
        setup(client, tmp_path, "owner", "initial")
    assert not (tmp_path / "api-key").exists()


def test_provision_administrator(httpserver: HTTPServer, tmp_path: Path) -> None:
    httpserver.expect_ordered_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": True}
    )
    httpserver.expect_ordered_request(
        "/onboarding/complete",
        method="POST",
        json={"authUser": "owner", "authPassword": "initial"},
    ).respond_with_json({"token": "session"})
    auth = {"Authorization": "Bearer session"}
    httpserver.expect_request("/auth/me", headers=auth).respond_with_json(
        {"user": {"role": "admin", "username": "owner"}}
    )
    httpserver.expect_request("/health/bootstrap").respond_with_json(
        {"onboardingRequired": False}
    )
    httpserver.expect_request("/auth/api-key", headers=auth).respond_with_json(
        {"apiKey": "new-key"}
    )
    httpserver.expect_request("/auth/logout").respond_with_json({})
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        setup(client, tmp_path, "owner", "initial")
    assert (tmp_path / "api-key").read_text() == "new-key"
