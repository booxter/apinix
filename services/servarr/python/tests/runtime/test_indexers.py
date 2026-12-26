import json
import os
from pathlib import Path

import pytest
from pytest_httpserver import HTTPServer

from apinix.manifest import Manifest, load_collection
from apinix_http import serve_json
from apinix_servarr.runtime import run

directory = Path(os.environ["SERVARR_SCHEMAS"])
schema = json.loads(next(directory.glob("sonarr/*/v5.json")).read_bytes())
spec = schema["resources"]["indexer"]
path = spec["path"]


@pytest.fixture
def indexer(httpserver: HTTPServer) -> None:
    current = {
        "name": "News",
        "id": 1,
        "implementation": "Newznab",
        "fields": [
            {"name": "baseUrl", "value": "https://news.example"},
            {"name": "apiPath", "value": "/api"},
            {"name": "apiKey", "value": "*****", "privacy": "apiKey"},
            {"name": "categories", "value": [42, 53]},
            {"name": "animeCategories", "value": [71]},
        ],
    }
    serve_json(httpserver, path, [current])


def declaration(**fields: object) -> Manifest:
    entries = {"News": {"fields": fields}}
    return Manifest([], [load_collection("indexer", spec, entries)])


@pytest.mark.usefixtures("indexer")
def test_numeric_categories_skip_lookup(httpserver: HTTPServer) -> None:
    desired = declaration(categories=[42, 53], animeCategories=71)
    assert run(httpserver.url_for("/"), desired, "key", None, preview=False) == ([], [])
    assert [request.path for request, _ in httpserver.log] == [path]


@pytest.mark.usefixtures("indexer")
def test_category_lists_share_one_lookup(httpserver: HTTPServer) -> None:
    desired = declaration(categories=["Local", 53], animeCategories="Recent")
    options = [{"name": "Local", "value": 42}, {"name": "Recent", "value": 71}]
    httpserver.expect_oneshot_request(
        f"{path}/action/newznabCategories", method="POST"
    ).respond_with_json({"options": options})
    assert run(httpserver.url_for("/"), desired, "key", None, preview=True) == ([], [])


@pytest.mark.usefixtures("indexer")
def test_changed_api_path_requires_key(httpserver: HTTPServer) -> None:
    desired = declaration(apiPath="/another", categories="Local")
    with pytest.raises(ValueError, match="Supply an API key"):
        run(httpserver.url_for("/"), desired, "key", None, preview=True)
