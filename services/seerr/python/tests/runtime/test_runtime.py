import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Response

from apinix.manifest import Manifest, Section
from apinix.operations import Write
from apinix_seerr.runtime import run


@pytest.mark.parametrize("secure", [True, False])
def test_csrf(httpserver: HTTPServer, *, secure: bool) -> None:
    path = "/api/v1/settings/main"
    response = Response('{"title":"Before"}', content_type="application/json")
    response.set_cookie("_csrf", "session", secure=secure)
    response.set_cookie("XSRF-TOKEN", "token", secure=secure)
    httpserver.expect_ordered_request(
        path, method="GET", headers={"X-Api-Key": "key"}
    ).respond_with_response(response)
    section = Section(
        "main",
        "/settings/main",
        {"title": "After"},
        Write({"path": "/settings/main", "method": "POST"}),
        {},
    )
    declaration = Manifest([section], [])
    url = httpserver.url_for("/api/v1")
    if secure:
        with pytest.raises(ValueError, match="HTTPS"):
            run(url, declaration, "key", None, preview=False)
        return
    httpserver.expect_ordered_request(
        path, method="POST", headers={"X-XSRF-TOKEN": "token"}, json=section.desired
    ).respond_with_json({})
    httpserver.expect_ordered_request(path, method="GET").respond_with_json(
        section.desired
    )
    assert run(url, declaration, "key", None, preview=False) == (["main.title"], [])
