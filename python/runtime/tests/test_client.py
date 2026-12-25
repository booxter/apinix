import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix.client import connect, retry_read


def test_plain_http_requires_loopback() -> None:
    with pytest.raises(ValueError, match="loopback"):
        connect("http://example.org", {})


def test_unavailable_server_retries_only_reads(
    httpserver: HTTPServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)

    httpserver.expect_ordered_request("/users", method="GET").respond_with_data(
        status=httpx.codes.SERVICE_UNAVAILABLE
    )
    httpserver.expect_ordered_request("/users", method="GET").respond_with_json([])
    httpserver.expect_ordered_request("/users", method="POST").respond_with_data(
        status=httpx.codes.SERVICE_UNAVAILABLE
    )
    with connect(httpserver.url_for("/"), {}) as client:
        users = retry_read(lambda: client.get("/users").raise_for_status())
        assert users.json() == []
        with pytest.raises(httpx.HTTPStatusError, match="503"):
            retry_read(lambda: client.post("/users").raise_for_status())
    httpserver.check_assertions()
