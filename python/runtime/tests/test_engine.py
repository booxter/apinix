import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.engine import Service
from apinix.manifest import Manifest, load_collection, load_manifest
from apinix.masked import Credentials
from apinix.reconcile import Settings
from apinix_http import replace_json, serve_json


def load_declaration(directory: Path, model: Settings, desired: Settings) -> Manifest:
    schema = directory / "schema.json"
    schema.write_text(json.dumps(model))
    manifest = directory / "manifest.json"
    manifest.write_text(json.dumps(desired))
    return load_manifest(schema, manifest)


@pytest.fixture
def owner_model() -> Settings:
    return {
        "sections": {
            "site": {
                "path": "/site",
                "settings": {
                    "type": "object",
                    "properties": {"owner": {"type": "integer", "reference": "users"}},
                },
                "write": {"method": "PUT", "path": "/site"},
            }
        },
        "resources": {
            "users": {
                "path": "/users",
                "identity": "name",
                "identifier": "id",
                "identifierType": "integer",
                "pattern": ".+",
                "settings": {"type": "object"},
                "create": True,
                "insert": {"method": "POST", "path": "/users"},
                "update": False,
                "remove": {"method": "DELETE", "path": "/users/{id}"},
            }
        },
    }


def test_new_settings_target(
    httpserver: HTTPServer, tmp_path: Path, owner_model: Settings
) -> None:
    declaration = load_declaration(
        tmp_path,
        owner_model,
        {
            "settings": {"site": {"owner": "alice"}},
            "resources": {"users": {"alice": {}}},
        },
    )
    site: Settings = {"owner": 0, "title": "before"}
    users: list[Settings] = []
    serve_json(httpserver, "/site", site)
    serve_json(httpserver, "/users", users)

    def create(request: Request) -> Response:
        users.append(request.get_json() | {"id": 42})
        site["title"] = "after"
        return Response(status=201)

    url = httpserver.url_for("/")
    expected = (["site.owner"], ["users.alice"])
    assert Service().run(url, {}, declaration, preview=True) == expected
    assert all(request.method == "GET" for request, _ in httpserver.log)
    httpserver.expect_oneshot_request("/users", method="POST").respond_with_handler(
        create
    )
    httpserver.expect_oneshot_request("/site", method="PUT").respond_with_handler(
        replace_json(site)
    )
    assert Service().run(url, {}, declaration, preview=False) == expected
    assert site == {"owner": 42, "title": "after"}
    assert Service().run(url, {}, declaration, preview=False) == ([], [])


@pytest.mark.parametrize("ids", [[], [1, 2]])
def test_invalid_settings_target_blocks_writes(
    httpserver: HTTPServer, tmp_path: Path, owner_model: Settings, ids: list[int]
) -> None:
    declaration = load_declaration(
        tmp_path,
        owner_model,
        {"settings": {"site": {"owner": "alice"}}, "resources": {"users": {"bob": {}}}},
    )
    serve_json(httpserver, "/users", [{"name": "alice", "id": i} for i in ids])
    serve_json(httpserver, "/site", {"owner": 0})
    with pytest.raises(ValueError, match=r"Unknown|ambiguous"):
        Service().run(httpserver.url_for("/"), {}, declaration, preview=False)
    assert all(request.method == "GET" for request, _ in httpserver.log)


def test_removed_settings_target(tmp_path: Path, owner_model: Settings) -> None:
    declaration: Settings = {
        "settings": {"site": {"owner": "old"}},
        "resources": {"users": {"old": {"absent": True}}},
    }
    with pytest.raises(ValueError, match="reference to removed"):
        load_declaration(tmp_path, owner_model, declaration)


def test_private_settings_target(tmp_path: Path, owner_model: Settings) -> None:
    source = tmp_path / "owner"
    schema = tmp_path / "model.json"
    schema.write_text(json.dumps(owner_model))
    config = tmp_path / "config.json"
    declaration = {
        "settingsFiles": {"site": {"owner": str(source)}},
        "resources": {"users": {"hidden": {"absent": True}}},
    }
    config.write_text(json.dumps(declaration))
    load_manifest(schema, config, offline=True)
    source.write_text("hidden")
    with pytest.raises(ValueError, match="reference to removed") as error:
        load_manifest(schema, config)
    assert "hidden" not in str(error.value)


@pytest.mark.parametrize(
    ("choice", "selected", "saved"),
    [
        ({"namedIds": {"High": 4}}, "High", 4),
        (
            {
                "type": "array",
                "items": {
                    "type": "integer",
                    "namedIds": {"High": 4},
                    "allowOtherIds": True,
                },
            },
            [7, "High", 4],
            [7, 4, 4],
        ),
        ({"namedFlags": {"Read": 1, "Write": 2}}, ["Read", "Write"], 3),
        ({"namedFlags": {"Read": 1}}, [], 0),
        ({"namedFlags": {"Read": 1}}, 8, 8),
    ],
)
def test_nested_choice_matches_numeric_setting(
    httpserver: HTTPServer,
    tmp_path: Path,
    choice: Settings,
    selected: object,
    saved: int | list[int],
) -> None:
    setting = {"type": "number", **choice}
    options = {"type": "object", "properties": {"value": setting}}
    agent = {
        "path": "/agent",
        "settings": {"type": "object", "properties": {"options": options}},
        "write": {"method": "POST", "path": "/agent"},
    }
    declaration = load_declaration(
        tmp_path,
        {"sections": {"agent": agent}},
        {"settings": {"agent": {"options": {"value": selected}}}},
    )
    serve_json(httpserver, "/agent", {"options": {"value": saved}})
    assert Service().run(httpserver.url_for("/"), {}, declaration, preview=False) == (
        [],
        [],
    )


@pytest.mark.parametrize(
    "invalid",
    [
        {"kind": "unsupported"},
        {"update": True},
        {"create": True},
        {"create": "yes"},
        {"write": {"path": "//other", "method": "PUT"}},
        {"insert": {"path": "/rows", "method": "GET"}},
        {"write": {"path": "/rows", "method": "POST", "typo": {}}},
    ],
)
def test_invalid_resource_blocks_the_entire_plan(
    httpserver: HTTPServer, invalid: Settings
) -> None:
    model: Settings = {
        "path": "/objects",
        "identity": "name",
        "pattern": ".+",
        "create": False,
        "update": False,
        "settings": {"type": "object"},
    }
    first = load_collection("first", model, {"ok": {}})

    def run() -> None:
        second = load_collection("second", model | invalid, {"later": {}})
        Service().run(
            httpserver.url_for("/"), {}, Manifest([], [first, second]), preview=False
        )

    with pytest.raises(ValueError, match="second"):
        run()
    assert not httpserver.log


def test_readback_detects_drift_in_an_unchanged_entry(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    model = load_collection(
        "users",
        {
            "path": "/users",
            "identity": "name",
            "pattern": ".+",
            "settings": {"type": "object"},
            "create": True,
            "update": False,
            "insert": {"method": "POST", "path": "/users"},
        },
        {"alice": {"enabled": True}, "bob": {}},
    )
    alice: Settings = {"name": "alice", "enabled": True}
    users = [alice]

    def create(request: Request) -> Response:
        users.append(request.get_json())
        alice["enabled"] = False
        return Response(status=201)

    serve_json(httpserver, "/users", users)
    httpserver.expect_oneshot_request("/users", method="POST").respond_with_handler(
        create
    )
    state = tmp_path / "credentials"
    state.write_text('{"existing": "digest"}')
    service = Service(credentials=Credentials(state, b"key"))
    with pytest.raises(
        ValueError, match=r"users\.alice: settings differ after update: enabled"
    ):
        service.run(httpserver.url_for("/"), {}, Manifest([], [model]), preview=False)
    assert json.loads(state.read_text()) == {"existing": "digest"}


def test_ignored_removal_reports_remaining_entry(httpserver: HTTPServer) -> None:
    model = load_collection(
        "people",
        {
            "path": "/people",
            "identity": "name",
            "identifier": "id",
            "pattern": ".+",
            "settings": {"type": "object"},
            "create": False,
            "update": False,
            "remove": {"method": "DELETE", "path": "/people/{id}"},
        },
        {"old": {"absent": True}},
    )
    serve_json(httpserver, "/people", [{"name": "old", "id": 1}])
    private = Manifest([], [replace(model, private=True)])
    assert Service().run(httpserver.url_for("/"), {}, private, preview=True) == (
        ["people (private: 1)"],
        [],
    )
    httpserver.expect_oneshot_request("/people/1", method="DELETE").respond_with_data(
        status=204
    )
    with pytest.raises(ValueError, match=r"people: still present after removal.*old"):
        Service().run(httpserver.url_for("/"), {}, Manifest([], [model]), preview=False)


@pytest.mark.parametrize("replace", [True, False])
def test_partial_update_and_restart(
    httpserver: HTTPServer, tmp_path: Path, *, replace: bool
) -> None:
    network = {
        "path": "/network",
        "settings": {"type": "object"},
        "write": {"method": "POST", "path": "/network"},
        "partial": True,
        "replaceFields": ["proxy"] if replace else [],
        "restart": True,
    }
    declaration = load_declaration(
        tmp_path,
        {"sections": {"network": network}},
        {"settings": {"network": {"proxy": {"enabled": True}, "same": 1}}},
    )
    marker = tmp_path / "restart-required"
    service = Service(restart_marker=marker)
    url = httpserver.url_for("/")
    proxy: Settings = {"enabled": False, "password": "private"}

    def update(request: Request) -> Response:
        if replace:
            proxy.clear()
        proxy.update(request.get_json()["proxy"])
        return Response(status=204)

    serve_json(httpserver, "/network", {"proxy": proxy, "same": 1})
    expected = proxy | {"enabled": True} if replace else {"enabled": True}
    httpserver.expect_oneshot_request(
        "/network", method="POST", json={"proxy": expected}
    ).respond_with_handler(update)

    assert service.run(url, {}, declaration, preview=True) == (["network.proxy"], [])
    assert proxy["enabled"] is False
    assert not marker.exists()
    assert service.run(url, {}, declaration, preview=False) == (["network.proxy"], [])
    assert proxy == {"enabled": True, "password": "private"}
    assert marker.exists()
    marker.unlink()
    assert service.run(url, {}, declaration, preview=False) == ([], [])
    assert not marker.exists()


def test_wrapped_settings(httpserver: HTTPServer, tmp_path: Path) -> None:
    section = {
        "path": "/authorize",
        "readMethod": "POST",
        "envelope": "settings",
        "settings": {"type": "object"},
        "write": {"method": "PATCH", "path": "/settings"},
        "partial": True,
    }
    declaration = load_declaration(
        tmp_path,
        {"sections": {"server": section}},
        {"settings": {"server": {"enabled": True}}},
    )
    settings = {"enabled": False}

    def update(request: Request) -> Response:
        settings.update(request.get_json())
        return Response(status=204)

    httpserver.expect_request("/authorize", method="POST").respond_with_handler(
        lambda _: Response(json.dumps({"settings": settings, "user": "admin"}))
    )
    httpserver.expect_oneshot_request(
        "/settings", method="PATCH", json={"enabled": True}
    ).respond_with_handler(update)
    url = httpserver.url_for("/")
    service = Service()
    assert service.run(url, {}, declaration, preview=False) == (["server.enabled"], [])
    assert settings == {"enabled": True}
    assert service.run(url, {}, declaration, preview=False) == ([], [])


@pytest.fixture
def tiles() -> Settings:
    write = {"method": "POST", "path": "/tiles"}
    return {
        "ordered": True,
        "identity": ["type", "title"],
        "optionalIdentity": ["title"],
        "settings": {"type": "object"},
        "pattern": ".+",
        "path": "/tiles",
        "create": True,
        "update": True,
        "insert": write,
        "write": write,
    }


def test_ordered_collection_requires_bulk_update_capability(tiles: Settings) -> None:
    with pytest.raises(ValueError, match="tiles: capabilities"):
        load_collection("tiles", tiles | {"update": False}, [{"type": 2}])


def test_ordered_collection(httpserver: HTTPServer, tiles: Settings) -> None:
    model = load_collection(
        "tiles",
        tiles,
        [{"type": 2, "enabled": False}, {"type": 3, "title": "New"}],
    )
    others = [{"type": 1}, {"type": 4}]
    before = {"type": 2, "id": 99, "enabled": True}
    updated = [before | {"enabled": False}, {"type": 3, "title": "New"}, *others]
    httpserver.expect_ordered_request("/tiles", method="GET").respond_with_json(
        [*others, before]
    )
    httpserver.expect_ordered_request(
        "/tiles", method="POST", json=updated
    ).respond_with_json({})
    updated = [updated[0], updated[1] | {"id": 100}, *others]
    httpserver.expect_request("/tiles", method="GET").respond_with_json(updated)
    url = httpserver.url_for("/")
    declaration = Manifest([], [model])
    Service().run(url, {}, declaration, preview=False)
    assert Service().run(url, {}, declaration, preview=False) == ([], [])


def test_partial_parent_and_child_updates(httpserver: HTTPServer) -> None:
    model = load_collection(
        "users",
        {
            "identity": "name",
            "identifier": "id",
            "path": "/users",
            "pattern": ".+",
            "settings": {"type": "object"},
            "create": False,
            "update": True,
            "partial": True,
            "write": {"method": "PATCH", "path": "/users/{id}"},
            "children": {
                "prefs": {
                    "method": "PUT",
                    "path": "/prefs/{key}",
                    "parentQuery": "user",
                }
            },
        },
        {"alice": {"enabled": True, "prefs": {"web": {"theme": "dark"}}}},
    )
    user = {"id": 1, "name": "alice", "enabled": False}
    prefs: Settings = {"theme": "light", "language": "de"}

    def patch(request: Request) -> Response:
        user.update(request.get_json())
        return Response(status=204)

    serve_json(httpserver, "/users", [user])
    httpserver.expect_oneshot_request(
        "/users/1", method="PATCH", json={"enabled": True}
    ).respond_with_handler(patch)
    serve_json(httpserver, "/prefs/web", prefs)
    httpserver.expect_request(
        "/prefs/web", method="PUT", query_string={"user": "1"}
    ).respond_with_handler(replace_json(prefs))

    service = Service()
    url = httpserver.url_for("/")
    declaration = Manifest([], [model])
    assert service.run(url, {}, declaration, preview=False) == (["users.alice"], [])
    assert user["enabled"] is True
    assert prefs == {"theme": "dark", "language": "de"}

    # Only the child has drifted. The parent must not receive another PATCH.
    prefs["theme"] = "light"
    assert service.run(url, {}, declaration, preview=False) == (["users.alice"], [])
    assert prefs == {"theme": "dark", "language": "de"}
    assert service.run(url, {}, declaration, preview=False) == ([], [])


def test_read_part_after_creation(httpserver: HTTPServer) -> None:
    model = load_collection(
        "projects",
        {
            "identity": "name",
            "identifier": "id",
            "path": "/projects",
            "pattern": ".+",
            "settings": {"type": "object"},
            "create": True,
            "update": True,
            "insert": {
                "path": "/projects",
                "method": "POST",
                "project": {"name": "name"},
            },
            "parts": {
                "prefs": {
                    "path": "/projects/{id}/prefs",
                    "method": "POST",
                    "body": "prefs",
                }
            },
            "readParts": ["prefs"],
        },
        {"docs": {"prefs": {"theme": "dark"}}},
    )
    project = {"name": "docs", "id": 1}
    prefs = {"theme": "dark", "locale": "de"}
    path = "/projects/1/prefs"
    httpserver.expect_ordered_request("/projects", method="GET").respond_with_json([])
    httpserver.expect_ordered_request(
        "/projects", method="POST", json={"name": "docs"}
    ).respond_with_json(project)
    httpserver.expect_ordered_request(path, method="GET").respond_with_json(
        {"locale": "de"}
    )
    httpserver.expect_ordered_request(
        path, method="POST", json=prefs
    ).respond_with_json(prefs)
    # Both writes succeeded. A failed readback must not cause a retry
    # to create a second project or resend its preferences.
    httpserver.expect_ordered_request("/projects", method="GET").respond_with_data(
        status=500
    )
    httpserver.expect_request("/projects", method="GET").respond_with_json(
        [project, {"name": "other", "id": 2}]
    )
    httpserver.expect_request(path, method="GET").respond_with_json(prefs)
    url = httpserver.url_for("/")
    declaration = Manifest([], [model])
    with pytest.raises(httpx.HTTPStatusError):
        Service().run(url, {}, declaration, preview=False)
    assert Service().run(url, {}, declaration, preview=False) == ([], [])


def test_reconcile_project_with_owner_and_preferences(
    httpserver: HTTPServer, tmp_path: Path
) -> None:
    common = {
        "identity": "slug",
        "identifier": "uid",
        "pattern": ".+",
        "create": False,
        "update": False,
        "settings": {"type": "object"},
    }
    resources = {
        "people": common
        | {
            "path": "/people",
            "envelope": "members",
            "pagination": {
                "query": "p",
                "page": "number",
                "total": "count",
            },
        },
        "projects": common
        | {
            "path": "/projects",
            "create": True,
            "update": True,
            "insert": {"method": "POST", "path": "/projects"},
            "write": {"method": "PUT", "path": "/projects/{uid}"},
            "templatePath": "/templates",
            "fieldLayout": {
                "selector": "kind",
                "fields": "options",
                "name": "key",
                "value": "data",
            },
            "fieldsByImplementation": {"Team": {"lead": {"reference": "people"}}},
            "children": {
                "preferences": {
                    "path": "/preferences/{key}",
                    "method": "PUT",
                    "parentQuery": "project",
                }
            },
        },
    }
    project = {
        "kind": "Team",
        "options": {"lead": "amy"},
        "preferences": {"web": {"theme": "dark"}},
    }
    declaration = load_declaration(
        tmp_path,
        {"sections": {}, "resources": resources},
        {"resources": {"projects": {"docs": project}}},
    )

    httpserver.expect_request("/people", query_string="").respond_with_json(
        {"number": 1, "count": 2, "members": [{"slug": "bob", "uid": 1}]}
    )
    httpserver.expect_request("/people", query_string="p=2").respond_with_json(
        {"number": 2, "count": 2, "members": [{"slug": "amy", "uid": 2}]}
    )
    httpserver.expect_request("/templates").respond_with_json(
        [
            {
                "kind": "Team",
                "uid": "template",
                "options": [{"key": "lead", "data": 0}, {"key": "size", "data": 3}],
            }
        ]
    )
    projects: list[Settings] = []
    preferences: Settings = {"theme": "light", "language": "de"}

    def projects_api(request: Request) -> Response:
        if request.method == "POST":
            row = request.get_json()
            if "uid" in row:
                return Response("IDs are server assigned", status=400)
            projects.append(row | {"uid": "assigned"})
            return Response(json.dumps(projects[-1]), status=201)
        return Response(json.dumps(projects))

    def preferences_api(request: Request) -> Response:
        if request.method == "PUT":
            preferences.clear()
            preferences.update(request.get_json())
        return Response(json.dumps(preferences))

    httpserver.expect_request("/projects").respond_with_handler(projects_api)
    httpserver.expect_request(
        "/preferences/web", query_string={"project": "assigned"}
    ).respond_with_handler(preferences_api)

    service = Service()
    url = httpserver.url_for("/")
    assert service.run(url, {}, declaration, preview=True) == ([], ["projects.docs"])
    assert not projects
    assert service.run(url, {}, declaration, preview=False) == ([], ["projects.docs"])
    assert projects == [
        {
            "uid": "assigned",
            "slug": "docs",
            "kind": "Team",
            "options": [{"key": "lead", "data": 2}, {"key": "size", "data": 3}],
        }
    ]
    assert preferences == {"theme": "dark", "language": "de"}

    preferences["theme"] = "light"
    assert service.run(url, {}, declaration, preview=False) == (["projects.docs"], [])
    assert preferences == {"theme": "dark", "language": "de"}
    assert service.run(url, {}, declaration, preview=False) == ([], [])
    assert len(projects) == 1
