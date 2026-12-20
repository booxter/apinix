import pytest
from pytest_httpserver import HTTPServer

from apinix.engine import Service
from apinix.manifest import Manifest, load_collection
from apinix.reconcile import Settings


@pytest.mark.parametrize(
    "invalid", [{"kind": "unsupported"}, {"update": True}, {"create": True}]
)
def test_bad_adapter_blocks_the_entire_plan(
    httpserver: HTTPServer, invalid: Settings
) -> None:
    model: Settings = {
        "path": "/objects",
        "identity": "name",
        "pattern": ".+",
        "settings": {"type": "object"},
    }
    first = load_collection("first", model, {"ok": {}})
    second = load_collection("second", model | invalid, {"later": {}})
    with pytest.raises(ValueError, match="second"):
        Service().run(httpserver.url_for("/"), {}, Manifest([], [first, second]), False)
    assert not httpserver.log
