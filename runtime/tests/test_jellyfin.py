from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.client import MissingResource
from apinix.jellyfin import run
from apinix.manifest import Manifest, Reference, Section, load_collection


def declaration(password: Path) -> Manifest:
    resource = {
        "identity": "Name",
        "pattern": ".+",
        "create": True,
        "update": True,
        "settings": {"type": "object"},
    }
    libraries = load_collection("libraries", resource | {"path": "/libraries"}, {})
    users = load_collection(
        "users",
        resource | {"path": "/Users"},
        {
            "alice": {
                "passwordFile": str(password),
                "policy": {"enabledFolderNames": ["Movies"], "EnableAllFolders": False},
            }
        },
    )
    users.references["policy.enabledFolderNames"] = Reference(
        "libraries", "EnabledFolders", True
    )
    return Manifest(
        [Section("system", "/system", {"Name": "Home"})], [users, libraries]
    )


def test_missing_library_prevents_all_writes(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    httpserver.expect_request("/libraries", method="GET").respond_with_json([])
    httpserver.expect_request("/Users", method="GET").respond_with_json([])
    with pytest.raises(MissingResource, match="Movies"):
        run(
            httpserver.url_for("/"),
            declaration(tmp_path / "missing"),
            "key",
            False,
            None,
        )
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_new_user_preserves_server_defaults(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    password = tmp_path / "password"
    password.write_text("secret\n")
    httpserver.expect_request("/libraries").respond_with_json(
        [{"Name": "Movies", "ItemId": "id"}]
    )
    httpserver.expect_request("/system", method="GET").respond_with_json(
        {"Name": "Home"}
    )
    initial = {
        "Name": "alice",
        "Id": "user",
        "Policy": {"EnableAllFolders": True, "IsHidden": True},
    }
    policy = {"EnabledFolders": ["id"], "EnableAllFolders": False, "IsHidden": True}
    httpserver.expect_oneshot_request("/Users", method="GET").respond_with_json([])
    httpserver.expect_request(
        "/Users/New", method="POST", json={"Name": "alice", "Password": "secret"}
    ).respond_with_json(initial)
    httpserver.expect_request(
        "/Users/user/Policy", method="POST", json=policy
    ).respond_with_data(status=204)
    httpserver.expect_request("/Users", method="GET").respond_with_json(
        [initial | {"Policy": policy}]
    )
    model = declaration(password)
    url = httpserver.url_for("/")
    assert run(url, model, "key", False, None) == ([], ["users.alice"])
    assert run(url, model, "key", True, None) == ([], [])
