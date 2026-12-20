import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix.reconcile import reconcile
from apinix.servarr.client import SettingsResource, read_collection


def test_invalid_response(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/settings").respond_with_json({})
    with httpx.Client() as client, pytest.raises(ValueError, match="numeric ID"):
        SettingsResource(client, httpserver.url_for("/settings")).read()


def test_rejected_update(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/settings").respond_with_json({"id": 1})
    httpserver.expect_request("/settings/1", method="PUT").respond_with_data(status=403)
    with httpx.Client() as client:
        resource = SettingsResource(client, httpserver.url_for("/settings"))
        with pytest.raises(httpx.HTTPStatusError) as error:
            reconcile(resource, {"enabled": True}, preview=False)
    assert error.value.response.status_code == 403


def test_paged_list(httpserver: HTTPServer) -> None:
    first = {"page": 1, "totalRecords": 2, "records": [{"id": 1}]}
    second = first | {"page": 2, "records": [{"id": 2}]}
    httpserver.expect_request("/items", query_string="").respond_with_json(first)
    httpserver.expect_request("/items", query_string="page=2").respond_with_json(second)
    with httpx.Client() as client:
        assert read_collection(client, httpserver.url_for("/items")) == [
            {"id": 1},
            {"id": 2},
        ]


def test_incomplete_list_is_unsafe(httpserver: HTTPServer) -> None:
    httpserver.expect_request("/items").respond_with_json(
        {"page": 1, "totalRecords": 3, "records": []}
    )
    with httpx.Client() as client, pytest.raises(ValueError, match="inconsistent"):
        read_collection(client, httpserver.url_for("/items"))
