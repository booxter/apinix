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


def test_preview_server_resources(httpserver: HTTPServer) -> None:
    resource = {
        "pattern": ".+",
        "create": True,
        "update": True,
        "settings": {"type": "object"},
    }
    tasks = load_collection(
        "scheduledTasks",
        resource | {"identity": "Key", "path": "/tasks"},
        {"Scan": {"triggers": [{"Type": "DailyTrigger", "TimeOfDayTicks": 0}]}},
    )
    devices = load_collection(
        "devices",
        resource | {"identity": "DeviceId", "path": "/devices"},
        {"tv": {"CustomName": "Bedroom"}},
    )
    keys = load_collection(
        "apiKeys", resource | {"identity": "AppName", "path": "/keys"}, {"Client": {}}
    )
    httpserver.expect_request("/tasks").respond_with_json(
        [{"Id": "1", "Key": "Scan", "Triggers": []}]
    )
    httpserver.expect_request("/devices").respond_with_data(status=404)
    httpserver.expect_request("/keys").respond_with_json({"Items": []})
    manifest = Manifest([], [tasks, devices, keys])
    changes, created = run(httpserver.url_for("/"), manifest, "key", True, None)
    assert changes == ["scheduledTasks.Scan"]
    assert set(created) == {"devices.tv", "apiKeys.Client"}
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.mark.parametrize("kind", ["DailyTrigger", "IntervalTrigger", "WeeklyTrigger"])
def test_incomplete_trigger(httpserver: HTTPServer, kind: str) -> None:
    tasks = load_collection(
        "scheduledTasks",
        {
            "pattern": ".+",
            "identity": "Key",
            "path": "/tasks",
            "settings": {"type": "object"},
        },
        {"Scan": {"triggers": [{"Type": kind}]}},
    )
    httpserver.expect_request("/tasks").respond_with_json([{"Id": "1", "Key": "Scan"}])
    with pytest.raises(ValueError, match="missing"):
        run(httpserver.url_for("/"), Manifest([], [tasks]), "key", False, None)
