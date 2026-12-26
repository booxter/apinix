import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.manifest import Manifest, load_collection
from apinix.reconcile import Settings
from apinix_http import serve_json
from apinix_seerr.runtime import run

directory = Path(os.environ["SEERR_SCHEMAS"])
resources = json.loads(next(directory.glob("*/v1.json")).read_bytes())["resources"]
path = "/api/v1/settings/sonarr"


def apply(server: HTTPServer, **fields: object) -> None:
    shows = load_collection("sonarr", resources["sonarr"], {"Shows": fields})
    run(server.url_for("/api/v1"), Manifest([], [shows]), "key", None, preview=False)


@pytest.fixture
def connection(httpserver: HTTPServer) -> Settings:
    current: Settings = {
        "name": "Shows",
        "id": 1,
        "apiKey": "saved",
        "hostname": "127.0.0.1",
        "useSsl": False,
        "port": httpserver.port,
        "baseUrl": "/sonarr/",
        "activeProfileName": "HD",
        "activeProfileId": 5,
    }
    serve_json(httpserver, path, [current])
    return current


def test_refresh_profile_ids(httpserver: HTTPServer, connection: Settings) -> None:
    def save(request: Request) -> Response:
        connection.update(request.get_json())
        return Response(status=204)

    httpserver.expect_request(f"{path}/1", method="PUT").respond_with_handler(save)
    for identifier in (42, 43):
        httpserver.expect_oneshot_request(
            "/sonarr/api/v3/qualityprofile",
            method="GET",
            headers={"X-Api-Key": "saved"},
        ).respond_with_json([{"id": identifier, "name": "HD"}, {"id": 9, "name": "SD"}])
        apply(httpserver, activeProfileName="HD", activeAnimeProfileName="SD")
        assert connection["activeProfileId"] == identifier
        assert connection["activeAnimeProfileId"] == 9


def test_tag_lists_share_lookup_and_clear_independently(
    httpserver: HTTPServer, connection: Settings
) -> None:
    def save(request: Request) -> Response:
        connection.update(request.get_json())
        return Response(status=204)

    httpserver.expect_request(f"{path}/1", method="PUT").respond_with_handler(save)
    httpserver.expect_oneshot_request("/sonarr/api/v3/tag").respond_with_json(
        [{"id": 3, "label": "requested"}, {"id": 7, "label": "anime"}]
    )
    apply(httpserver, tags=["requested", 5], animeTags="anime")
    assert connection["tags"] == [3, 5]
    assert connection["animeTags"] == [7]

    apply(httpserver, tags=[], animeTags=[7])
    assert connection["tags"] == []
    assert connection["animeTags"] == [7]


def test_same_label_on_two_servers(
    httpserver: HTTPServer, connection: Settings
) -> None:
    movies = connection | {"baseUrl": "/radarr", "name": "Movies", "tags": [9]}
    connection["tags"] = [4]
    serve_json(httpserver, "/api/v1/settings/radarr", [movies])
    collections = []
    for server, name, identifier in (("radarr", "Movies", 9), ("sonarr", "Shows", 4)):
        serve_json(
            httpserver, f"/{server}/api/v3/tag", [{"label": "shared", "id": identifier}]
        )
        collections.append(
            load_collection(server, resources[server], {name: {"tags": ["shared"]}})
        )
    result = run(
        httpserver.url_for("/api/v1"),
        Manifest([], collections),
        "key",
        None,
        preview=False,
    )
    assert result == ([], [])


@pytest.mark.usefixtures("connection")
@pytest.mark.parametrize("matches", [0, 2])
@pytest.mark.parametrize(
    ("endpoint", "label", "field"),
    [
        ("qualityprofile", "name", "activeProfileName"),
        ("tag", "label", "tags"),
    ],
)
def test_unique_match_required(
    httpserver: HTTPServer, matches: int, endpoint: str, label: str, field: str
) -> None:
    serve_json(
        httpserver,
        f"/sonarr/api/v3/{endpoint}",
        [{"id": i, label: "HD"} for i in range(matches)],
    )
    with pytest.raises(ValueError, match="unknown or ambiguous"):
        apply(httpserver, **{field: "HD"})
    assert all(request.method == "GET" for request, _ in httpserver.log)


@pytest.mark.usefixtures("connection")
def test_explicit_id_skips_lookup(httpserver: HTTPServer) -> None:
    apply(httpserver, activeProfileName="HD", activeProfileId=5)
    assert [request.path for request, _ in httpserver.log] == [path]


@pytest.mark.usefixtures("connection")
def test_changed_destination_requires_key(httpserver: HTTPServer) -> None:
    with pytest.raises(ValueError, match="Supply an API key"):
        apply(httpserver, activeProfileName="HD", baseUrl="/elsewhere")
    assert [request.path for request, _ in httpserver.log] == [path]
