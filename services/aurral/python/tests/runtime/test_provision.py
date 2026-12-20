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
        setup(client, tmp_path, "owner", database)
    assert not (tmp_path / "api-key").exists()
