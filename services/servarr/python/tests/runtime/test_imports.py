import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, load_collection
from apinix.reconcile import Settings
from apinix_http import serve_json
from apinix_servarr.runtime import run

directory = Path(os.environ["SERVARR_SCHEMAS"])
schema = json.loads(next(directory.glob("radarr/*/v3.json")).read_bytes())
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
