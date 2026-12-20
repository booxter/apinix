import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix.engine import SettingsResource
from apinix.manifest import Section
from apinix.operations import Write
from apinix.reconcile import plan_settings
from apinix.resources import read_collection


def settings(client: httpx.Client) -> SettingsResource:
    write = Write({"method": "PUT", "path": "/settings/{version}"})
    return SettingsResource(client, Section("test", "/settings", {}, write, {}))


def test_string_route_id() -> None:
    write = Write({"method": "PUT", "path": "/settings/{key}"})
    assert write.settings_id({"key": "blue"}, "string") == "blue"
    for invalid in (1, "", ".."):
        with pytest.raises(ValueError, match="identifier"):
            write.settings_id({"key": invalid}, "string")
    for invalid in ("1", True):
        with pytest.raises(ValueError, match="identifier"):
            write.settings_id({"key": invalid}, "integer")


def test_invalid_response(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/settings").respond_with_json({})
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="identifier"),
    ):
        settings(client).read()


def test_rejected_update(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/settings").respond_with_json({"version": 1})
    httpserver.expect_request("/settings/1", method="PUT").respond_with_data(status=403)
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        resource = settings(client)
        with pytest.raises(httpx.HTTPStatusError) as error:
            plan_settings(resource, {"enabled": True}).apply()
    assert error.value.response.status_code == 403


def test_paged_list(httpserver: HTTPServer) -> None:
    first = {"number": 1, "count": 2, "items": [{"id": 1}]}
    second = first | {"number": 2, "items": [{"id": 2}]}
    httpserver.expect_request("/items", query_string="").respond_with_json(first)
    httpserver.expect_request("/items", query_string="p=2").respond_with_json(second)
    with httpx.Client(base_url=httpserver.url_for("/")) as client:
        assert read_collection(
            client,
            httpserver.url_for("/items"),
            "items",
            {"query": "p", "page": "number", "total": "count"},
        ) == [
            {"id": 1},
            {"id": 2},
        ]


@pytest.mark.parametrize("total", [4, 5])
def test_nested_offset_pages(httpserver: HTTPServer, total: int) -> None:
    httpserver.expect_request("/items", query_string="").respond_with_json(
        {"info": {"number": 1, "count": 4}, "items": [{"id": 1}, {"id": 2}, {"id": 3}]}
    )
    httpserver.expect_request("/items", query_string="skip=3").respond_with_json(
        {"info": {"number": 2, "count": total}, "items": [{"id": 4}]}
    )
    with httpx.Client(base_url=httpserver.url_for("/")) as client:

        def read() -> list[dict[str, object]]:
            return read_collection(
                client,
                "/items",
                "items",
                {
                    "query": "skip",
                    "page": "number",
                    "total": "count",
                    "metadata": "info",
                    "offset": True,
                },
            )

        if total == 4:
            assert [row["id"] for row in read()] == [1, 2, 3, 4]
        else:
            with pytest.raises(ValueError, match="total changed"):
                read()


def test_incomplete_list_is_unsafe(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/items").respond_with_json(
        {"number": 1, "count": 3, "items": []}
    )
    with (
        httpx.Client(base_url=httpserver.url_for("/")) as client,
        pytest.raises(ValueError, match="inconsistent"),
    ):
        read_collection(
            client,
            httpserver.url_for("/items"),
            "items",
            {"query": "p", "page": "number", "total": "count"},
        )
