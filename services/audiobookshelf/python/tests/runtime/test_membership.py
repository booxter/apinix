from pytest_httpserver import HTTPServer

from apinix.client import connect
from apinix.manifest import Manifest, load_collection
from apinix_audiobookshelf.runtime import Audiobookshelf


def test_replacing_last_playlist_item_preserves_playlist(
    httpserver: HTTPServer,
) -> None:
    old = {"libraryItemId": "old"}
    new = {"libraryItemId": "new"}
    path = "/api/playlists"
    model = load_collection(
        "playlists",
        {
            "path": path,
            "identity": "name",
            "identifier": "id",
            "kind": "membership",
            "envelope": "playlists",
            "pattern": ".+",
            "settings": {"type": "object"},
            "create": False,
            "update": True,
            "partial": True,
            "write": {"path": path + "/{id}", "method": "PATCH"},
        },
        {"drive": {"items": [new]}},
    )
    current = {"name": "drive", "id": "one"}

    def snapshot(item: dict[str, str]) -> None:
        httpserver.expect_ordered_request(path, method="GET").respond_with_json(
            {"playlists": [{**current, "items": [item]}]}
        )

    snapshot(old)
    for action, member in (("add", new), ("remove", old)):
        httpserver.expect_ordered_request(
            f"{path}/one/batch/{action}", method="POST", json={"items": [member]}
        ).respond_with_json({"items": [old, new] if action == "add" else [new]})
    httpserver.expect_ordered_request(
        f"{path}/one", method="PATCH", json={"items": [new]}
    ).respond_with_json({})
    snapshot(new)
    with connect(httpserver.url_for("/"), {}) as client:
        service = Audiobookshelf()
        service.plan(client, Manifest([], [model])).apply(client)
