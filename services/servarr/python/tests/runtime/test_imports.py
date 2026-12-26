import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response

from apinix.manifest import Manifest, load_collection, load_manifest
from apinix.reconcile import Settings
from apinix_http import replace_json, serve_json
from apinix_servarr.runtime import run
from apinix_servarr.runtime.providers import named_fields

directory = Path(os.environ["SERVARR_SCHEMAS"])
schema_path = next(directory.glob("radarr/*/v3.json"))
schema = json.loads(schema_path.read_bytes())
spec = schema["resources"]["importlist"]
path = spec["path"]


@pytest.fixture
def source(httpserver: HTTPServer) -> Settings:
    current: Settings = {
        "name": "Source",
        "id": 1,
        "implementation": "RadarrImport",
        "fields": [
            {"name": "apiKey", "value": "*****", "privacy": "apiKey"},
            {"name": "baseUrl", "value": "https://original.example"},
            {"name": "profileIds", "value": [7]},
            {"name": "tagIds", "value": []},
        ],
    }
    serve_json(httpserver, path, [current])
    return current


def declaration(**settings: object) -> Manifest:
    lists = load_collection("importlist", spec, {"Source": settings})
    return Manifest([], [lists])


def test_masked_key_survives_settings_apply(
    httpserver: HTTPServer, source: Settings, tmp_path: Path
) -> None:
    key = tmp_path / "source-key"
    desired = declaration(secretFiles={"apiKey": str(key)})
    config = tmp_path / "ui.json"
    config.write_text('{"settings": {"ui": {"showRelativeDates": true}}}')
    ui = load_manifest(schema_path, config)
    serve_json(httpserver, "/api/v3/config/ui", {"id": 1, "showRelativeDates": True})

    def apply(manifest: Manifest) -> list[str]:
        updated, _ = run(
            httpserver.url_for("/"), manifest, "key", tmp_path / "state", preview=False
        )
        return updated

    for value in ("first", "rotated"):
        key.write_text(value)
        httpserver.expect_oneshot_request(f"{path}/1", method="PUT").respond_with_json(
            source
        )
        assert apply(desired) == ["importlist.Source"]
        assert apply(desired) == []
        assert apply(ui) == []
        assert apply(desired) == []


@pytest.mark.usefixtures("source")
def test_partial_update_with_ids_skips_actions(httpserver: HTTPServer) -> None:
    desired = declaration(fields={"profileIds": 7, "tagIds": []})
    assert run(httpserver.url_for("/"), desired, "key", None, preview=False) == ([], [])
    assert [request.path for request, _ in httpserver.log] == [path]


@pytest.mark.usefixtures("source")
def test_partial_update_rejects_files_for_filters(httpserver: HTTPServer) -> None:
    desired = declaration(secretFiles={"profileIds": "/run/unused"})
    with pytest.raises(ValueError, match=r"fields\.profileIds"):
        run(httpserver.url_for("/"), desired, "key", None, preview=False)


@pytest.mark.usefixtures("source")
def test_new_source_requires_key(httpserver: HTTPServer) -> None:
    desired = declaration(fields={"baseUrl": "https://new.example", "tagIds": "hd"})
    with pytest.raises(ValueError, match="Supply an API key"):
        run(httpserver.url_for("/"), desired, "key", None, preview=False)
    assert [request.path for request, _ in httpserver.log] == [path]


def test_preview_uses_declared_source(
    httpserver: HTTPServer, source: Settings, tmp_path: Path
) -> None:
    key = tmp_path / "source-key"
    key.write_text("new-key")
    desired = declaration(
        fields={"baseUrl": "https://new.example", "profileIds": ["HD", 7]},
        secretFiles={"apiKey": str(key)},
    )
    httpserver.expect_oneshot_request(
        f"{path}/action/getProfiles", method="POST"
    ).respond_with_json({"options": [{"name": "HD", "value": 8}]})
    report = run(
        httpserver.url_for("/"), desired, "key", tmp_path / "state", preview=True
    )
    assert report == (["importlist.Source"], [])
    (_, _), (request, _) = httpserver.log
    body = request.get_json()
    assert body["id"] == source["id"]
    values = {field["name"]: field.get("value") for field in body["fields"]}
    assert values["baseUrl"] == "https://new.example"
    assert values["apiKey"] == "new-key"
    assert values["profileIds"] == [7]
    assert not (tmp_path / "state").exists()


def sonarr_list(identifier: int, name: str) -> Settings:
    return {
        "name": name,
        "id": identifier,
        "implementation": "SonarrImport",
        "fields": [
            {"name": "baseUrl", "value": f"https://{name}.example"},
            {"name": "languageProfileIds", "value": []},
        ],
    }


@pytest.mark.parametrize("missing", [False, True])
def test_language_profiles_belong_to_each_source(
    httpserver: HTTPServer, *, missing: bool
) -> None:
    sonarr = json.loads(next(directory.glob("sonarr/*/v5.json")).read_bytes())
    lists = sonarr["resources"]["importlist"]
    route = lists["path"]
    east = sonarr_list(1, "east")
    west = sonarr_list(2, "west")
    serve_json(httpserver, route, [east, west])
    for row in (east, west):
        httpserver.expect_request(
            f"{route}/{row['id']}", method="PUT"
        ).respond_with_handler(replace_json(row))

    inventories = {
        "https://east.example": [{"name": "French", "value": 42}],
        "https://west.example": [] if missing else [{"name": "French", "value": 53}],
    }

    def profiles(request: Request) -> Response:
        source_url = named_fields(request.get_json())["baseUrl"]["value"]
        data = json.dumps({"options": inventories[str(source_url)]})
        return Response(data, mimetype="application/json")

    httpserver.expect_request(
        f"{route}/action/getLanguageProfiles", method="POST"
    ).respond_with_handler(profiles)
    entries = {
        name: {"fields": {"languageProfileIds": "French"}} for name in ("east", "west")
    }
    desired = Manifest([], [load_collection("importlist", lists, entries)])
    url = httpserver.url_for("/")
    if missing:
        with pytest.raises(ValueError, match="unknown or ambiguous"):
            run(url, desired, "key", None, preview=False)
        assert all(request.method != "PUT" for request, _ in httpserver.log)
        return

    run(url, desired, "key", None, preview=False)
    assert named_fields(east)["languageProfileIds"]["value"] == [42]
    assert named_fields(west)["languageProfileIds"]["value"] == [53]
    assert run(url, desired, "key", None, preview=False) == ([], [])
