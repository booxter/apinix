import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, load_collection
from apinix_servarr.runtime import Servarr


def test_ignored_reorder_reports_drift(httpserver: HTTPServer) -> None:
    profiles = load_collection(
        "delayprofile",
        {
            "kind": "delay",
            "path": "/profiles",
            "identity": ["tags"],
            "identifier": "id",
            "pattern": ".+",
            "rankField": "order",
            "settings": {"type": "object"},
            "create": False,
            "update": False,
        },
        {"first": {"tags": [2], "order": 1}, "default": {"tags": []}},
    )
    httpserver.expect_request("/profiles", method="GET").respond_with_json(
        [
            {"id": 1, "tags": [], "order": 3},
            {"id": 2, "tags": [1], "order": 1},
            {"id": 3, "tags": [2], "order": 2},
        ]
    )
    httpserver.expect_oneshot_request(
        "/profiles/reorder/3", method="PUT"
    ).respond_with_data("")
    with pytest.raises(ValueError, match="order differs"):
        Servarr().run(
            httpserver.url_for("/"), {}, Manifest([], [profiles]), preview=False
        )
