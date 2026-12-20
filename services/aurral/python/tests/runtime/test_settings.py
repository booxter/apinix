from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, Section
from apinix.operations import Write
from apinix_aurral.runtime import run


def test_partial_settings(httpserver: HTTPServer) -> None:
    path = "/settings"
    headers = {"X-Api-Key": "test"}
    desired: dict[str, object] = {"inbox": {"news": True}}
    model = Section(
        "server",
        path,
        desired,
        Write({"method": "POST", "path": path}),
        {},
        partial=True,
        replace_fields=frozenset({"inbox"}),
    )
    current = {"inbox": {"news": False, "shows": False}, "onboardingComplete": True}
    changed = {"inbox": {"news": True, "shows": False}}
    httpserver.expect_ordered_request(
        path, method="GET", headers=headers
    ).respond_with_json(current)
    httpserver.expect_ordered_request(
        path, method="POST", headers=headers, json=changed
    ).respond_with_json({})
    httpserver.expect_request(path, method="GET", headers=headers).respond_with_json(
        current | changed
    )
    url = httpserver.url_for("/")
    declaration = Manifest([model], [])
    assert run(url, declaration, "test", None, preview=False) == (["server.inbox"], [])
    assert run(url, declaration, "test", None, preview=True) == ([], [])
