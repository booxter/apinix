import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, load_collections
from apinix.reconcile import Settings
from apinix_http import serve_json
from apinix_seerr.runtime import run

directory = Path(os.environ["SEERR_SCHEMAS"])
schema = json.loads(next(directory.glob("*/v1.json")).read_bytes())


def reconcile(server: HTTPServer, rules: Settings, **connections: object) -> None:
    declaration: Settings = {"resources": {"overrideRules": rules, **connections}}
    collections = load_collections(schema, declaration, {}, offline=False)
    run(
        server.url_for("/api/v1"), Manifest([], collections), "key", None, preview=False
    )


@pytest.mark.parametrize("condition", [{}, {"userEmails": []}, {"users": "3,7"}])
def test_match_user_condition(httpserver: HTTPServer, condition: Settings) -> None:
    serve_json(
        httpserver,
        "/api/v1/overrideRule",
        [
            {"id": 10, "users": "7,3", "profileId": 5},
            {"id": 11, "users": None, "profileId": 6},
        ],
    )
    profile = 5 if "users" in condition else 6
    reconcile(httpserver, {"rule": condition | {"profileId": profile}})


def test_user_references_fail_before_writing(
    httpserver: HTTPServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("apinix.client.sleep", lambda _: None)
    serve_json(
        httpserver,
        "/api/v1/user",
        {
            "pageInfo": {"page": 1, "results": 1},
            "results": [{"id": 3, "email": "alice@example.org"}],
        },
    )
    serve_json(httpserver, "/api/v1/overrideRule", [])
    rules: Settings = {
        "first": {"users": "3"},
        "second": {"userEmails": ["alice@example.org"]},
    }
    with pytest.raises(ValueError, match="duplicate identity"):
        reconcile(httpserver, rules)
    rules["second"] = {"userEmails": ["missing@example.org"]}
    with pytest.raises(ValueError, match="Unknown users"):
        reconcile(httpserver, rules)
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.fixture
def servers(httpserver: HTTPServer) -> None:
    connection = {
        "hostname": "127.0.0.1",
        "port": httpserver.port,
        "useSsl": False,
        "apiKey": "saved",
    }
    serve_json(
        httpserver,
        "/api/v1/settings/radarr",
        [
            connection | {"name": "Movies", "id": 1, "baseUrl": "/movies"},
            connection | {"name": "UHD", "id": 2, "baseUrl": "/uhd"},
        ],
    )
    serve_json(
        httpserver,
        "/api/v1/settings/sonarr",
        [
            connection | {"name": "Shows", "id": 1, "baseUrl": "/shows"},
        ],
    )


@pytest.mark.usefixtures("servers")
@pytest.mark.parametrize("tags", ["3,7", [3, 7]])
def test_explicit_actions_need_no_inventory(
    httpserver: HTTPServer, tags: object
) -> None:
    serve_json(
        httpserver,
        "/api/v1/overrideRule",
        [{"id": 10, "radarrServiceId": 1, "profileId": 5, "tags": "3,7"}],
    )
    reconcile(
        httpserver, {"rule": {"radarrServiceId": 1, "profileId": 5, "tags": tags}}
    )
    assert all(request.path.startswith("/api/v1/") for request, _ in httpserver.log)


@pytest.mark.usefixtures("servers")
def test_actions_on_selected_connection(httpserver: HTTPServer) -> None:
    serve_json(
        httpserver,
        "/api/v1/overrideRule",
        [
            {"id": 10, "radarrServiceId": 1, "profileId": 5, "tags": "3"},
            {"id": 11, "radarrServiceId": 2, "profileId": 8, "tags": "9"},
            {"id": 12, "sonarrServiceId": 1, "profileId": 6},
        ],
    )
    for path, identifier in (("movies", 5), ("uhd", 8), ("shows", 6)):
        serve_json(
            httpserver,
            f"/{path}/api/v3/qualityprofile",
            [{"name": "HD", "id": identifier}],
        )
    serve_json(httpserver, "/movies/api/v3/tag", [{"label": "shared", "id": 3}])
    serve_json(httpserver, "/uhd/api/v3/tag", [{"label": "shared", "id": 9}])
    reconcile(
        httpserver,
        {
            "regular": {"radarr": "Movies", "profileName": "HD", "tags": ["shared"]},
            "large": {"radarrServiceId": 2, "profileName": "HD", "tags": ["shared"]},
            "tv": {"sonarr": "Shows", "profileName": "HD"},
        },
    )
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.mark.usefixtures("servers")
@pytest.mark.parametrize("target", [{}, {"radarr": "Movies", "sonarr": "Shows"}])
def test_unambiguous_target_required(httpserver: HTTPServer, target: Settings) -> None:
    serve_json(httpserver, "/api/v1/overrideRule", [])
    with pytest.raises(ValueError, match="exactly one"):
        reconcile(httpserver, {"rule": target | {"profileName": "HD"}})


@pytest.mark.usefixtures("servers")
@pytest.mark.parametrize("matches", [0, 2])
@pytest.mark.parametrize(
    ("endpoint", "label", "action"),
    [
        ("qualityprofile", "name", {"profileName": "HD"}),
        ("tag", "label", {"tags": ["HD"]}),
    ],
)
def test_failed_lookup_blocks_connection_update(
    httpserver: HTTPServer, matches: int, endpoint: str, label: str, action: Settings
) -> None:
    serve_json(httpserver, "/api/v1/overrideRule", [])
    serve_json(
        httpserver,
        f"/movies/api/v3/{endpoint}",
        [{label: "HD", "id": i} for i in range(matches)],
    )
    with pytest.raises(ValueError, match="unknown or ambiguous"):
        reconcile(
            httpserver,
            {"rule": {"radarr": "Movies", **action}},
            radarr={"Movies": {"isDefault": True}},
        )
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.mark.usefixtures("servers")
def test_rule_cannot_redirect_saved_key(httpserver: HTTPServer) -> None:
    serve_json(httpserver, "/api/v1/overrideRule", [])
    with pytest.raises(ValueError, match="Supply an API key"):
        reconcile(
            httpserver,
            {"rule": {"radarrServiceId": 1, "profileName": "HD"}},
            radarr={"Movies": {"baseUrl": "/other"}},
        )
    assert all(request.path.startswith("/api/v1/") for request, _ in httpserver.log)
