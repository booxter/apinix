import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.client import MissingResourceError
from apinix.manifest import Manifest, Section, load_collection, load_manifest
from apinix.operations import Write
from apinix_http import replace_json, serve_json
from apinix_jellyfin.runtime import run

directory = Path(os.environ["JELLYFIN_SCHEMAS"])
resources = json.loads(next(directory.glob("*/schema.json")).read_bytes())["resources"]


def declaration(password: Path) -> Manifest:
    libraries = load_collection("libraries", resources["libraries"], {})
    users = load_collection(
        "users",
        resources["users"],
        {
            "alice": {
                "passwordFile": str(password),
                "displayPreferences": {
                    "Browser": {"usersettings": {"ShowSidebar": True}}
                },
                "policy": {"enabledFolderNames": ["Movies"], "EnableAllFolders": False},
            }
        },
    )
    return Manifest(
        [
            Section(
                "system",
                "/system",
                {"Name": "Home"},
                Write({"path": "/system", "method": "POST"}),
                {},
            )
        ],
        [users, libraries],
    )


def test_missing_library_prevents_all_writes(
    httpserver: HTTPServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)

    httpserver.expect_request(
        "/Library/VirtualFolders", method="GET"
    ).respond_with_json([])
    httpserver.expect_request("/Users", method="GET").respond_with_json([])
    with pytest.raises(MissingResourceError, match="Movies"):
        run(
            httpserver.url_for("/"),
            declaration(tmp_path / "missing"),
            "key",
            None,
            preview=False,
        )
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_new_user_preserves_server_defaults(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    password = tmp_path / "password"
    password.write_text("secret\n")
    httpserver.expect_request("/Library/VirtualFolders").respond_with_json(
        [{"Name": "Movies", "ItemId": "id"}]
    )
    httpserver.expect_request("/system", method="GET").respond_with_json(
        {"Name": "Home"}
    )
    users: list[dict[str, object]] = []
    preferences: dict[str, object] = {"ShowSidebar": False, "Other": 42}

    def create(request: Request) -> Response:
        user = {
            "Name": request.get_json()["Name"],
            "Id": "user",
            "Policy": {"EnableAllFolders": True, "IsHidden": True},
        }
        users.append(user)
        return Response(json.dumps(user))

    def set_policy(request: Request) -> Response:
        users[0]["Policy"] = request.get_json()
        return Response(status=204)

    policy = {"EnabledFolders": ["id"], "EnableAllFolders": False, "IsHidden": True}
    serve_json(httpserver, "/Users", users)
    httpserver.expect_oneshot_request(
        "/Users/New", method="POST", json={"Name": "alice", "Password": "secret"}
    ).respond_with_handler(create)
    httpserver.expect_oneshot_request(
        "/Users/user/Policy", method="POST"
    ).respond_with_handler(set_policy)
    path = "/DisplayPreferences/usersettings"
    params = {"client": "Browser", "userId": "user"}
    httpserver.expect_request(
        path, method="GET", query_string=params
    ).respond_with_handler(lambda _: Response(json.dumps(preferences)))
    httpserver.expect_oneshot_request(
        path, method="POST", query_string=params
    ).respond_with_handler(replace_json(preferences))
    model = declaration(password)
    url = httpserver.url_for("/")
    assert run(url, model, "key", None, preview=False) == ([], ["users.alice"])
    assert users == [{"Name": "alice", "Id": "user", "Policy": policy}]
    assert preferences == {"ShowSidebar": True, "Other": 42}
    assert run(url, model, "key", None, preview=True) == ([], [])
    assert run(url, model, "key", None, preview=False) == ([], [])


def test_preview_server_resources(httpserver: HTTPServer) -> None:
    tasks = load_collection(
        "scheduledTasks",
        resources["scheduledTasks"],
        {"Scan": {"triggers": [{"Type": "DailyTrigger", "TimeOfDayTicks": 0}]}},
    )
    devices = load_collection(
        "devices",
        resources["devices"],
        {"tv": {"CustomName": "Bedroom"}},
    )
    keys = load_collection("apiKeys", resources["apiKeys"], {"Client": {}})
    httpserver.expect_request("/ScheduledTasks").respond_with_json(
        [{"Id": "1", "Key": "Scan", "Triggers": []}]
    )
    httpserver.expect_request("/Devices/Options").respond_with_data(status=404)
    httpserver.expect_request("/Auth/Keys").respond_with_json({"Items": []})
    manifest = Manifest([], [tasks, devices, keys])
    changes, created = run(httpserver.url_for("/"), manifest, "key", None, preview=True)
    assert changes == ["scheduledTasks.Scan"]
    assert set(created) == {"devices.tv", "apiKeys.Client"}
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.mark.parametrize("status", [None, "Disabled", "Restart", "Active"])
def test_only_defer_tasks_awaiting_their_plugin(
    httpserver: HTTPServer, monkeypatch: pytest.MonkeyPatch, status: str | None
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)
    plugin = "a" * 32
    plugins = load_collection(
        "plugins", resources["plugins"], {plugin: {"name": "Example", "enabled": True}}
    )
    tasks = load_collection(
        "scheduledTasks",
        resources["scheduledTasks"],
        {"Scan": {"providedByPlugin": plugin, "triggers": []}},
    )
    manifest = Manifest([], [tasks, plugins])
    current = [{"Id": plugin, "Status": status}] if status else []
    httpserver.expect_request("/Plugins").respond_with_json(current)
    httpserver.expect_request("/ScheduledTasks").respond_with_json([])
    url = httpserver.url_for("/")
    if status == "Active":
        with pytest.raises(MissingResourceError, match="Scan"):
            run(url, manifest, "key", None, preview=False)
    else:
        changes, _ = run(url, manifest, "key", None, preview=True)
        assert "scheduledTasks.Scan (pending restart)" in changes

        tasks.entries["Typo"] = {}
        with pytest.raises(MissingResourceError, match="Typo"):
            run(url, manifest, "key", None, preview=False)
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_check_private_provider_when_loaded(tmp_path: Path) -> None:
    plugin = "a" * 32
    source = tmp_path / "plugins.json"
    config = tmp_path / "config.json"
    task = {"providedByPlugin": plugin}
    config.write_text(
        json.dumps(
            {
                "resourceFiles": {"plugins": str(source)},
                "resources": {"scheduledTasks": {"Scan": task}},
            }
        )
    )
    schema = next(directory.glob("*/schema.json"))
    load_manifest(schema, config, offline=True)
    source.write_text("{}")
    with pytest.raises(ValueError, match="providedByPlugin"):
        load_manifest(schema, config)
    source.write_text(json.dumps({plugin: {"enabled": True}}))
    load_manifest(schema, config)


def test_library_type_is_immutable(httpserver: HTTPServer) -> None:
    model = load_collection(
        "libraries", resources["libraries"], {"Films": {"collectionType": "movies"}}
    )
    httpserver.expect_request("/Library/VirtualFolders").respond_with_json(
        [{"Name": "Films", "CollectionType": "tvshows", "ItemId": "3"}]
    )
    with pytest.raises(ValueError, match="cannot change collectionType"):
        run(httpserver.url_for("/"), Manifest([], [model]), "key", None, preview=False)


@pytest.mark.parametrize("view", ["", ".", "..", "a/b"])
def test_bad_view_cannot_create_an_account(view: str) -> None:
    with pytest.raises(ValueError, match="displayPreferences"):
        load_collection(
            "users",
            resources["users"],
            {"alice": {"displayPreferences": {"client": {view: {}}}}},
        )


def test_required_initial_password(httpserver: HTTPServer) -> None:
    model = load_collection("users", resources["users"], {"alice": {}})
    httpserver.expect_request("/Users", method="GET").respond_with_json([])
    with pytest.raises(ValueError, match="missing passwordFile"):
        run(httpserver.url_for("/"), Manifest([], [model]), "key", None, preview=False)
    assert all(request.method == "GET" for request, _ in httpserver.log)
