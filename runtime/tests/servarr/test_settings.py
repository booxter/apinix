import httpx
import pytest
from pytest_httpserver import HTTPServer

from apinix.reconcile import reconcile
from apinix.servarr.client import SettingsResource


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
