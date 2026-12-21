"""Verify discovered routes and the resulting configuration contract."""

import json
import os
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI
from openapi_schema_validator import OAS30WriteValidator
from openapi_spec_validator import validate
from pytest_httpserver import HTTPServer

from apinix.manifest import load_manifest
from apinix_audiobookshelf.runtime import run
from apinix_audiobookshelf.schema import extract
from apinix_audiobookshelf.schema.coverage import REVIEWED
from apinix_audiobookshelf.schema.openapi import discover
from apinix_schema.coverage import operations
from apinix_schema.enrich import child, request


@pytest.mark.parametrize(
    "source", sorted(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
)
def test_library_folder_inputs(source: Path) -> None:
    api = discover(source)
    paths = child(api, "paths")
    components = {"components": api["components"]}
    create = OAS30WriteValidator(components | request(paths, "/api/libraries"))
    update = OAS30WriteValidator(
        components | request(paths, "/api/libraries/{id}", "patch")
    )
    for key in ("path", "fullPath"):
        folders = [{key: "/books"}]
        create.validate({"name": "Books", "folders": folders})
        update.validate({"folders": folders})
    existing = {"folders": [{"id": "e4bb1afb-4a4f-4dd6-8be0-e615d233185b"}]}
    update.validate(existing)
    assert not create.is_valid({"name": "Books", **existing})
    assert not create.is_valid({"name": "Books"})
    assert not update.is_valid({"folders": [{}]})


def test_discovered_api() -> None:
    known: set[str] = set()
    for source in Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir():
        api = discover(source)
        validate(api)
        known.update(operations(OpenAPI.model_validate(api)))
        paths = api["paths"]
        assert isinstance(paths, dict)
        assert "post" in paths["/api/authorize"]
        assert "patch" in paths["/api/settings"]
        assert "get" in paths["/api/items/{id}/ebook"]
        assert "get" in paths["/api/items/{id}/ebook/{fileid}"]
    assert not REVIEWED - known


@pytest.fixture
def schema(tmp_path: Path) -> Path:
    source = next(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
    path = tmp_path / "schema.json"
    path.write_text(
        json.dumps(extract(OpenAPI.model_validate(discover(source)), source.name))
    )
    return path


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_new_operation_requires_review(tmp_path: Path, method: str) -> None:
    source = next(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
    for file in ("openapi.json", "models.json"):
        (tmp_path / file).symlink_to(source / file)
    routes = json.loads((source / "routes.json").read_bytes())
    routes[f"{method} /api/new"] = {"file": "example.js"}
    (tmp_path / "routes.json").write_text(json.dumps(routes))
    with pytest.raises(ValueError, match=f"{method} /api/new"):
        extract(OpenAPI.model_validate(discover(tmp_path)), source.name)


def test_missing_adapter_endpoint_stops_translation(tmp_path: Path) -> None:
    source = next(Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir())
    for file in ("openapi.json", "models.json"):
        (tmp_path / file).symlink_to(source / file)
    routes = json.loads((source / "routes.json").read_bytes())
    del routes["POST /api/collections/:id/batch/add"]
    (tmp_path / "routes.json").write_text(json.dumps(routes))
    with pytest.raises(ValueError, match="batch/add"):
        extract(OpenAPI.model_validate(discover(tmp_path)), source.name)


def test_empty_grant_cannot_expand_access(schema: Path, tmp_path: Path) -> None:
    device = {
        "name": "Reader",
        "email": "test@example.org",
        "availabilityOption": "specificUsers",
        "users": [],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"settings": {"email": {"ereaderDevices": [device]}}}))
    with pytest.raises(ValueError, match="minItems"):
        load_manifest(schema, path)


def test_folder_conflict_stops_apply(
    schema: Path, tmp_path: Path, httpserver: HTTPServer
) -> None:
    path = tmp_path / "manifest.json"
    library = {"folders": [{"fullPath": "/srv/new"}]}
    path.write_text(json.dumps({"resources": {"libraries": {"Books": library}}}))
    old = {"id": "one", "name": "Other", "folders": [{"fullPath": "/srv/new"}]}
    httpserver.expect_request("/api/libraries", method="GET").respond_with_json(
        {"libraries": [old]}
    )
    with pytest.raises(ValueError, match="belongs to another"):
        run(
            httpserver.url_for("/"),
            load_manifest(schema, path),
            "key",
            None,
            preview=False,
        )
