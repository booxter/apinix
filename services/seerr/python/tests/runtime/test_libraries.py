import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.manifest import Manifest, load_collections
from apinix.reconcile import Settings
from apinix_http import serve_json
from apinix_seerr.runtime import run

directory = Path(os.environ["SEERR_SCHEMAS"])
schema = json.loads(next(directory.glob("*/v1.json")).read_bytes())
path = "/api/v1/settings/plex/library"


def reconcile(server: HTTPServer, entries: Settings) -> None:
    declaration: Settings = {"resources": {"plexLibraries": entries}}
    collections = load_collections(schema, declaration, {}, offline=False)
    run(
        server.url_for("/api/v1"), Manifest([], collections), "key", None, preview=False
    )


@pytest.mark.parametrize("name", ["Missing", "Movies", "Series"])
def test_invalid_selection_blocks_all_writes(httpserver: HTTPServer, name: str) -> None:
    serve_json(
        httpserver,
        path,
        [
            {"id": "1", "name": "Series", "enabled": False},
            {"id": "2", "name": "Movies", "enabled": False},
            {"id": "3", "name": "Movies", "enabled": False},
        ],
    )
    error = "duplicate library" if name == "Series" else "unknown or ambiguous library"
    with pytest.raises(ValueError, match=error):
        reconcile(
            httpserver,
            {"1": {"enabled": True}, "other": {"name": name, "enabled": True}},
        )
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_recreated_library_and_duplicate_names(httpserver: HTTPServer) -> None:
    library: Settings = {"id": "1", "name": "Movies", "enabled": True}
    records = [library]
    serve_json(httpserver, path, records)
    entries: Settings = {"films": {"name": "Movies", "enabled": True}}
    reconcile(httpserver, entries)

    def update(request: Request) -> Response:
        library.update(request.get_json())
        return Response(status=204)

    library.update(id="2", enabled=False)
    httpserver.expect_request(
        f"{path}/2", method="PUT", json={"enabled": True}
    ).respond_with_handler(update)
    reconcile(httpserver, entries)
    assert library["enabled"] is True

    records.append({"id": "3", "name": "Movies", "enabled": False})
    library["enabled"] = False
    reconcile(httpserver, {"2": {"enabled": True}})
    assert library["enabled"] is True
    assert records[1]["enabled"] is False
