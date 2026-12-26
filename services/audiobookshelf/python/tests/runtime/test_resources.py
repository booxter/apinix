import base64
import json
import os
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.manifest import load_manifest
from apinix_audiobookshelf.runtime import run
from apinix_audiobookshelf.schema import extract
from apinix_audiobookshelf.schema.openapi import discover
from apinix_http import replace_json, serve_json


@pytest.fixture
def schema(tmp_path: Path) -> Path:
    release = max(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
    path = tmp_path / "schema.json"
    path.write_text(
        json.dumps(extract(OpenAPI.model_validate(discover(release)), release.name))
    )
    return path


def reconcile(
    server: HTTPServer, schema: Path, declaration: object, *, preview: bool = False
) -> tuple[list[str], list[str]]:
    manifest = schema.with_name("manifest.json")
    manifest.write_text(json.dumps(declaration))
    return run(
        server.url_for("/"),
        load_manifest(schema, manifest),
        "test.e30.signature",
        schema.with_name("state"),
        preview=preview,
    )


def test_shares_reject_generic_writes_before_reading(
    schema: Path, httpserver: HTTPServer
) -> None:
    model = json.loads(schema.read_text())
    model["resources"]["shares"]["write"] = {"method": "PUT", "path": "/shares"}
    schema.write_text(json.dumps(model))
    with pytest.raises(ValueError, match="shares: conflicting custom lifecycle"):
        reconcile(httpserver, schema, {"resources": {"shares": {"one": {}}}})
    assert not httpserver.log


ISSUE_READER = {
    "resources": {
        "apiKeys": {"reader": {"issue": True, "userId": "alice", "isActive": True}}
    }
}


def serve_keys(server: HTTPServer, concurrent_file: Path | None = None) -> str:
    path = "/api/api-keys"
    key = {"name": "reader", "userId": "alice", "isActive": True}
    keys: list[dict[str, object]] = []
    payload = base64.urlsafe_b64encode(json.dumps({"keyId": "one"}).encode()).decode()
    token = f"test.{payload}.signature"

    def issue(_: Request) -> Response:
        issued: dict[str, object] = {**key, "id": "one"}
        keys.append(issued)
        if concurrent_file is not None:
            concurrent_file.parent.mkdir(mode=0o700, exist_ok=True)
            concurrent_file.write_text("already saved")
        return Response(json.dumps({"apiKey": {**issued, "apiKey": token}}))

    serve_json(server, path, {"apiKeys": keys})
    server.expect_oneshot_request(path, method="POST", json=key).respond_with_handler(
        issue
    )
    return token


def test_issue_once_and_fail_closed_after_token_loss(
    schema: Path, httpserver: HTTPServer
) -> None:
    file = schema.parent / "keys" / "reader"
    token = serve_keys(httpserver)
    assert reconcile(httpserver, schema, ISSUE_READER, preview=True) == (
        [],
        ["apiKeys.reader"],
    )
    assert not file.exists()

    reconcile(httpserver, schema, ISSUE_READER)
    assert file.read_text() == token
    assert reconcile(httpserver, schema, ISSUE_READER) == ([], [])
    file.unlink()
    with pytest.raises(ValueError, match="restore the saved key"):
        reconcile(httpserver, schema, ISSUE_READER)


def test_preserve_key_saved_during_issuance(
    schema: Path, httpserver: HTTPServer
) -> None:
    file = schema.parent / "keys" / "reader"
    serve_keys(httpserver, concurrent_file=file)
    with pytest.raises(FileExistsError):
        reconcile(httpserver, schema, ISSUE_READER)
    assert file.read_text() == "already saved"


@pytest.mark.parametrize(
    "conflict",
    [
        {"passwordFile": "/run/password"},
        {"managePassword": True},
        {"unlinkOpenID": True},
    ],
)
def test_openid_user_rejects_local_credentials(
    schema: Path, httpserver: HTTPServer, conflict: dict[str, object]
) -> None:
    user = {"providedByOpenID": True, **conflict}
    with pytest.raises(ValueError, match=r"users\.alice"):
        reconcile(httpserver, schema, {"resources": {"users": {"alice": user}}})
    assert not httpserver.log


def test_wait_for_openid_account_and_then_manage_it(
    schema: Path, httpserver: HTTPServer
) -> None:
    users: list[dict[str, object]] = []
    serve_json(httpserver, "/api/users", {"users": users})
    serve_json(httpserver, "/api/api-keys", {"apiKeys": []})
    account = {"providedByOpenID": True, "isActive": True}
    resources = {
        "users": {"alice": account},
        "apiKeys": {"reader": {"userName": "alice", "issue": True, "isActive": True}},
    }
    assert reconcile(httpserver, schema, {"resources": resources}) == (
        [
            "users.alice (waiting for OpenID login)",
            "apiKeys.reader (waiting for OpenID login)",
        ],
        [],
    )
    user: dict[str, object] = {
        "id": "one",
        "username": "alice",
        "isActive": False,
        "hasOpenIDLink": False,
    }
    users.append(user)
    declaration = {"resources": {"users": {"alice": account}}}
    with pytest.raises(ValueError, match="OpenID-linked"):
        reconcile(httpserver, schema, declaration)
    assert all(request.method == "GET" for request, _ in httpserver.log)

    def activate(_: Request) -> Response:
        user["isActive"] = True
        return Response(status=204)

    user["hasOpenIDLink"] = True
    httpserver.expect_oneshot_request(
        "/api/users/one", method="PATCH", json={"isActive": True}
    ).respond_with_handler(activate)
    assert reconcile(httpserver, schema, declaration) == (["users.alice"], [])
    assert reconcile(httpserver, schema, declaration) == ([], [])


def test_openid_bootstrap_preserves_devices_until_every_user_exists(
    schema: Path, httpserver: HTTPServer
) -> None:
    users: list[dict[str, object]] = [{"username": "bob", "id": "two"}]
    serve_json(httpserver, "/api/users", {"users": users})
    auth: dict[str, object] = {"authOpenIDAutoRegister": False}
    serve_json(httpserver, "/api/auth-settings", auth)
    httpserver.expect_oneshot_request(
        "/api/auth-settings", method="PATCH", json={"authOpenIDAutoRegister": True}
    ).respond_with_handler(replace_json(auth))

    device = {
        "name": "Reader",
        "email": "reader@example.org",
        "availabilityOption": "specificUsers",
    }
    original = [{**device, "users": ["old"]}]
    email: dict[str, object] = {"ereaderDevices": original}
    path = "/api/emails/settings"
    serve_json(httpserver, path, {"settings": email})

    def update(request: Request) -> Response:
        email.update(request.get_json())
        return Response(status=204)

    smtp = {"host": "mail.example.org"}
    httpserver.expect_oneshot_request(
        path, method="PATCH", json=smtp
    ).respond_with_handler(update)
    names = ["alice", "bob", "typo"]
    devices = [{**device, "userNames": names}]
    declaration = {
        "resources": {"users": {"alice": {"providedByOpenID": True}}},
        "settings": {
            "email": {**smtp, "ereaderDevices": devices},
            "authentication": {"authOpenIDAutoRegister": True},
        },
    }
    with pytest.raises(ValueError, match="Unknown"):
        reconcile(httpserver, schema, declaration)
    names.remove("typo")
    preview = reconcile(httpserver, schema, declaration, preview=True)
    assert "email.ereaderDevices (waiting for OpenID login)" in preview[0]
    assert all(request.method == "GET" for request, _ in httpserver.log)
    assert reconcile(httpserver, schema, declaration) == preview
    assert auth["authOpenIDAutoRegister"] is True
    assert email == {**smtp, "ereaderDevices": original}

    users.append({"username": "alice", "id": "one", "hasOpenIDLink": True})
    grants = {"ereaderDevices": [{**device, "users": ["one", "two"]}]}
    httpserver.expect_oneshot_request(
        path, method="PATCH", json=grants
    ).respond_with_handler(update)
    assert reconcile(httpserver, schema, declaration) == (["email.ereaderDevices"], [])
    assert email == {**smtp, **grants}
    assert reconcile(httpserver, schema, declaration) == ([], [])


def test_password_change_and_device_grant(schema: Path, httpserver: HTTPServer) -> None:
    file = schema.with_name("password")
    file.write_text("first")
    account = {"passwordFile": str(file), "managePassword": True}
    device = {
        "name": "Reader",
        "email": "reader@example.org",
        "availabilityOption": "specificUsers",
    }
    declaration = {
        "resources": {"users": {"alice": account}},
        "settings": {"email": {"ereaderDevices": [{**device, "userNames": ["alice"]}]}},
    }
    httpserver.expect_request("/api/users", method="GET").respond_with_json(
        {"users": [{"username": "alice", "id": "one"}]}
    )
    httpserver.expect_request("/api/emails/settings", method="GET").respond_with_json(
        {"settings": {"ereaderDevices": [{**device, "users": ["one"]}]}}
    )
    for password in ("first", "second"):
        file.write_text(password)
        httpserver.expect_oneshot_request(
            "/api/users/one", method="PATCH", json={"password": password}
        ).respond_with_json({})
        assert reconcile(httpserver, schema, declaration) == (["users.alice"], [])
        assert reconcile(httpserver, schema, declaration) == ([], [])


def test_replacing_last_playlist_item_preserves_playlist(
    schema: Path, httpserver: HTTPServer
) -> None:
    old = {"libraryItemId": "old"}
    new = {"libraryItemId": "new"}
    items = [old]
    playlist = {"name": "drive", "id": "one", "items": items}
    playlists = [playlist]

    def add(request: Request) -> Response:
        items.extend(request.get_json()["items"])
        return Response(json.dumps(playlist))

    def remove(request: Request) -> Response:
        for item in request.get_json()["items"]:
            items.remove(item)
        # Audiobookshelf deletes the playlist when its last item disappears.
        if not items:
            playlists.clear()
        return Response(json.dumps(playlist))

    path = "/api/playlists"
    serve_json(httpserver, path, {"playlists": playlists})
    httpserver.expect_oneshot_request(
        f"{path}/one/batch/add", method="POST", json={"items": [new]}
    ).respond_with_handler(add)
    httpserver.expect_oneshot_request(
        f"{path}/one/batch/remove", method="POST", json={"items": [old]}
    ).respond_with_handler(remove)
    httpserver.expect_oneshot_request(
        f"{path}/one", method="PATCH", json={"items": [new]}
    ).respond_with_json({})

    declaration = {"resources": {"playlists": {"drive": {"items": [new]}}}}
    assert reconcile(httpserver, schema, declaration) == (["playlists.drive"], [])
    assert playlists == [{"name": "drive", "id": "one", "items": [new]}]
    assert reconcile(httpserver, schema, declaration) == ([], [])


def test_partial_addition_stops_before_removing_existing_books(
    schema: Path, httpserver: HTTPServer
) -> None:
    current = {"name": "Shelf", "id": "a", "books": [{"id": "original"}]}
    httpserver.expect_request("/api/collections", method="GET").respond_with_json(
        {"collections": [current]}
    )
    httpserver.expect_request(
        "/api/collections/a/batch/add", method="POST"
    ).respond_with_json({"books": [{"id": "original"}, {"id": "one"}]})
    desired = {"books": ["one", "missing"]}
    with pytest.raises(ValueError, match="incomplete additions"):
        reconcile(
            httpserver, schema, {"resources": {"collections": {"Shelf": desired}}}
        )


def test_cannot_replace_provider_in_use(schema: Path, httpserver: HTTPServer) -> None:
    provider = {"id": "one", "name": "local", "url": "https://old.example.org"}
    httpserver.expect_request("/api/custom-metadata-providers").respond_with_json(
        {"providers": [provider]}
    )
    httpserver.expect_request("/api/libraries").respond_with_json(
        {"libraries": [{"provider": "custom-one"}]}
    )
    desired = {"url": "https://new.example.org", "mediaType": "book", "replace": True}
    with pytest.raises(ValueError, match="Move libraries"):
        reconcile(
            httpserver, schema, {"resources": {"metadataProviders": {"local": desired}}}
        )


def test_public_share_is_never_opened_in_preview(
    schema: Path, httpserver: HTTPServer
) -> None:
    httpserver.expect_request("/api/items/one", method="GET").respond_with_json(
        {"mediaType": "podcast"}
    )
    with pytest.raises(ValueError, match="book share readback"):
        reconcile(
            httpserver, schema, {"resources": {"shares": {"one": {}}}}, preview=True
        )


def test_podcast_retention_and_ambiguous_folder(
    schema: Path, httpserver: HTTPServer
) -> None:
    path = "/srv/audio/news"
    folders = [
        {"fullPath": "/srv", "id": "parent"},
        {"fullPath": "/srv/audio", "id": "audio"},
    ]
    library = {
        "id": "one",
        "name": "Podcasts",
        "mediaType": "podcast",
        "folders": folders,
    }
    httpserver.expect_request("/api/libraries").respond_with_json(
        {"libraries": [library]}
    )
    httpserver.expect_request("/api/libraries/one").respond_with_json(library)
    shows: list[dict[str, object]] = []

    def create(request: Request) -> Response:
        show = request.get_json()
        show["id"] = "show"
        # The server only honors retention on the media endpoint.
        show["media"]["maxEpisodesToKeep"] = 0
        shows.append(show)
        return Response(json.dumps(show))

    def update_media(request: Request) -> Response:
        shows[0]["media"] = request.get_json()
        return Response(status=204)

    httpserver.expect_request(
        "/api/libraries/one/items", method="GET"
    ).respond_with_handler(
        lambda _: Response(json.dumps({"total": len(shows), "results": shows}))
    )
    media = {"metadata": {"title": "News"}, "maxEpisodesToKeep": 5}
    podcast = {"libraryId": "one", "media": media}
    declaration = {"resources": {"podcasts": {path: podcast}}}
    with pytest.raises(ValueError, match="one podcast folder"):
        reconcile(httpserver, schema, declaration)

    podcast["folderId"] = "audio"
    httpserver.expect_oneshot_request(
        "/api/podcasts", method="POST"
    ).respond_with_handler(create)
    httpserver.expect_oneshot_request(
        "/api/items/show/media", method="PATCH", json=media
    ).respond_with_handler(update_media)
    assert reconcile(httpserver, schema, declaration) == ([], ["podcasts." + path])
    assert shows == [{**podcast, "path": path, "id": "show"}]
    assert reconcile(httpserver, schema, declaration) == ([], [])


@pytest.mark.parametrize("kind", ["collection", "series", "libraryItem"])
def test_open_and_close_feed(kind: str, schema: Path, httpserver: HTTPServer) -> None:
    settings = {
        "serverAddress": "https://example.org",
        "entityType": kind,
        "entityId": "a",
    }
    declaration = {"resources": {"feeds": {"news": settings}}}
    feeds: list[dict[str, object]] = []

    def open_feed(request: Request) -> Response:
        feeds.append(
            {
                **request.get_json(),
                "entityType": kind,
                "entityId": "a",
                "id": "f",
                "meta": {},
            }
        )
        return Response(status=204)

    def close_feed(_: Request) -> Response:
        feeds.pop()
        return Response(status=204)

    route = "item" if kind == "libraryItem" else kind
    serve_json(httpserver, "/api/feeds", {"feeds": feeds})
    httpserver.expect_oneshot_request(
        f"/api/feeds/{route}/a/open", method="POST"
    ).respond_with_handler(open_feed)
    httpserver.expect_oneshot_request(
        "/api/feeds/f/close", method="POST"
    ).respond_with_handler(close_feed)
    assert reconcile(httpserver, schema, declaration) == ([], ["feeds.news"])
    assert feeds == [{**settings, "slug": "news", "id": "f", "meta": {}}]
    assert reconcile(httpserver, schema, declaration) == ([], [])
    removed = {"resources": {"feeds": {"news": {"absent": True}}}}
    assert reconcile(httpserver, schema, removed) == (["feeds.news (remove)"], [])
    assert not feeds
    assert reconcile(httpserver, schema, removed) == ([], [])


def test_expiring_share_uses_private_slug(schema: Path, httpserver: HTTPServer) -> None:
    slug = schema.with_name("slug")
    slug.write_text("private")
    item: dict[str, object] = {
        "mediaType": "book",
        "media": {"id": "book"},
        "mediaItemShare": None,
    }
    share = {"slug": "private", "expiresAt": 1893456000000, "isDownloadable": False}

    def create_share(_: Request) -> Response:
        item["mediaItemShare"] = {
            **share,
            "id": "x",
            "expiresAt": "2030-01-01T00:00:00.000Z",
        }
        return Response(status=204)

    serve_json(httpserver, "/api/items/one", item)
    httpserver.expect_oneshot_request(
        "/api/share/mediaitem",
        method="POST",
        json={**share, "mediaItemId": "book", "mediaItemType": "book"},
    ).respond_with_handler(create_share)
    desired = {**share, "slugFile": str(slug)}
    del desired["slug"]
    declaration = {"resources": {"shares": {"one": desired}}}
    assert reconcile(httpserver, schema, declaration) == ([], ["shares.one"])
    assert reconcile(httpserver, schema, declaration) == ([], [])
    desired["isDownloadable"] = True
    with pytest.raises(ValueError, match="replace"):
        reconcile(httpserver, schema, declaration)


def test_keep_existing_library_folder_ids(schema: Path, httpserver: HTTPServer) -> None:
    old = {"id": "a", "fullPath": "/a"}
    new = {"fullPath": "/b"}
    library = {"id": "one", "name": "Books", "folders": [old]}
    httpserver.expect_oneshot_request("/api/libraries").respond_with_json(
        {"libraries": [library]}
    )
    httpserver.expect_oneshot_request(
        "/api/libraries/one", method="PATCH", json={"folders": [old, new]}
    ).respond_with_json({})
    updated = {**library, "folders": [old, {**new, "id": "b"}]}
    httpserver.expect_request("/api/libraries").respond_with_json(
        {"libraries": [updated]}
    )
    declaration = {"resources": {"libraries": {"Books": {"folders": [new]}}}}
    assert reconcile(httpserver, schema, declaration) == (["libraries.Books"], [])
    assert reconcile(httpserver, schema, declaration) == ([], [])
