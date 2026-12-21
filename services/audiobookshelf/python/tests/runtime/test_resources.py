import base64
import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import load_manifest
from apinix_audiobookshelf.runtime import run
from apinix_audiobookshelf.schema import translate


@pytest.fixture
def schema(tmp_path: Path) -> Path:
    release = max(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
    path = tmp_path / "schema.json"
    path.write_text(json.dumps(next(translate(release))[1]))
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


def test_issue_once_and_fail_closed_after_token_loss(
    schema: Path, httpserver: HTTPServer
) -> None:
    key = {"name": "reader", "userId": "alice", "isActive": True}
    declaration = {
        "resources": {
            "apiKeys": {"reader": {"issue": True, "userId": "alice", "isActive": True}}
        }
    }
    path = "/api/api-keys"
    file = schema.parent / "keys" / "reader"
    httpserver.expect_request(path, method="GET").respond_with_json({"apiKeys": []})
    assert reconcile(httpserver, schema, declaration, preview=True) == (
        [],
        ["apiKeys.reader"],
    )
    assert not file.exists()
    httpserver.clear()
    payload = base64.urlsafe_b64encode(json.dumps({"keyId": "one"}).encode()).decode()
    token = f"test.{payload}.signature"
    issued = {**key, "id": "one"}
    httpserver.expect_oneshot_request(path, method="GET").respond_with_json(
        {"apiKeys": []}
    )
    httpserver.expect_oneshot_request(path, method="POST", json=key).respond_with_json(
        {"apiKey": {**issued, "apiKey": token}}
    )
    httpserver.expect_request(path, method="GET").respond_with_json(
        {"apiKeys": [issued]}
    )
    reconcile(httpserver, schema, declaration)
    assert file.read_text() == token
    assert reconcile(httpserver, schema, declaration) == ([], [])
    file.unlink()
    with pytest.raises(ValueError, match="restore the saved key"):
        reconcile(httpserver, schema, declaration)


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
