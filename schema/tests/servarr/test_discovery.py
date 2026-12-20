import json
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.cli import main
from apinix_schema.servarr.collections import collections
from apinix_schema.servarr.discovery import (
    discover,
    specifications,
    writable_collections,
)


def routes(path: str, model: str = "Settings") -> dict[str, object]:
    request = {"schema": {"$ref": f"#/components/schemas/{model}"}}
    return {
        path: {"get": {"responses": {}}},
        path + "/{id}": {
            "put": {
                "requestBody": {"content": {"application/json": request}},
                "responses": {},
            }
        },
    }


def document(paths: dict[str, object]) -> dict[str, object]:
    settings = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "status": {"type": "string", "readOnly": True},
            "label": {"type": "string", "nullable": True},
            "mode": {"$ref": "#/components/schemas/Mode"},
            "count": {"type": "integer", "format": "int32", "minimum": 0},
        },
    }
    models = {
        "Settings": settings,
        "Mode": {"type": "string", "enum": ["a", "b"]},
        "Empty": {"type": "object", "properties": {"id": {"type": "integer"}}},
    }
    return {
        "openapi": "3.0.4",
        "info": {"title": "Test", "version": "1"},
        "components": {"schemas": models},
        "paths": paths,
    }


def test_discover_writable_sections() -> None:
    paths = routes("/api/v1/config/ui") | routes("/api/v1/config/new")
    paths.update(routes("/api/v1/config/host"))
    paths.update(routes("/api/v1/settings/general"))
    paths.update(routes("/api/v1/settings/metadata"))
    paths.update(routes("/api/v1/unrelated/other"))
    paths.update(routes("/api/v1/config/empty", "Empty"))
    paths.update(routes("/api/v1/config/ui/nested"))
    paths.update(routes("/api/v2/config/other"))
    paths["/api/v1/config/readonly"] = {"get": {"responses": {}}}
    api = OpenAPI.model_validate(document(paths))
    assert set(discover(api, 1)) == {"ui", "new", "metadata"}


def test_discover_identity_only_collections() -> None:
    tag = {
        "type": "object",
        "properties": {"id": {"type": "integer"}, "label": {"type": "string"}},
    }
    response = {"schema": {"type": "array", "items": tag}}
    route = {
        "get": {
            "responses": {
                "200": {"description": "OK", "content": {"application/json": response}}
            }
        },
        "post": {
            "requestBody": {"content": {"application/json": {"schema": tag}}},
            "responses": {},
        },
    }
    paths: dict[str, object] = {"/api/v1/tag": route, "/api/v1/command": route}
    resources = collections(OpenAPI.model_validate(document(paths)), 1)
    assert set(resources) == {"tag"}
    assert resources["tag"]["identity"] == "label"
    assert resources["tag"]["settings"]["properties"] == {}

    assert resources["tag"]["create"]
    assert not resources["tag"]["update"]

    update_only: dict[str, object] = {
        "/api/v1/tag": {"get": route["get"]},
        "/api/v1/tag/{id}": {"put": route["post"]},
    }
    resource = collections(OpenAPI.model_validate(document(update_only)), 1)["tag"]
    assert resource["update"]
    assert not resource["create"]

    response["schema"] = tag
    with pytest.raises(ValueError, match="array"):
        collections(OpenAPI.model_validate(document(paths)), 1)


def test_conflicting_routes() -> None:
    paths = routes("/api/v1/config/ui") | routes("/api/v1/settings/ui")
    with pytest.raises(ValueError, match="Conflicting settings routes"):
        discover(OpenAPI.model_validate(document(paths)), 1)


def test_bundled_versions(tmp_path: Path) -> None:
    for directory in ("Example.Api.V3", "Example.Api.V10", "Other.Api.V1"):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "openapi.json").touch()
    assert set(specifications(tmp_path, "Example")) == {3, 10}
    with pytest.raises(ValueError, match="MissingApp"):
        specifications(tmp_path, "MissingApp")


def test_versioned_settings(tmp_path: Path) -> None:
    output = tmp_path / "schemas"
    for version, group in [(1, "config"), (2, "settings")]:
        source = tmp_path / f"Example.Api.V{version}" / "openapi.json"
        source.parent.mkdir()
        path = f"/api/v{version}/{group}/ui"
        source.write_text(json.dumps(document(routes(path))))

    main(
        [
            str(tmp_path),
            "--application",
            "Example",
            "--version",
            "7",
            "--output",
            str(output),
        ]
    )
    result = json.loads((output / "v1.json").read_text())
    newer = json.loads((output / "v2.json").read_text())
    assert result["version"] == newer["version"] == "7"
    assert result["sections"]["ui"]["path"] == "/api/v1/config/ui"
    assert newer["sections"]["ui"]["path"] == "/api/v2/settings/ui"
    assert result["sections"]["ui"]["settings"]["properties"] == {
        "label": {"type": "string"},
        "mode": {"type": "string", "enum": ["a", "b"]},
        "count": {
            "type": "integer",
            "format": "int32",
            "minimum": 0,
            "maximum": 2147483647,
        },
    }


def test_missing_model_reports_endpoint() -> None:
    api = OpenAPI.model_validate(document(routes("/api/v1/config/ui", "Unknown")))
    with pytest.raises(ValueError, match="PUT /api/v1/config/ui"):
        discover(api, 1)


def test_no_compatible_sections() -> None:
    api = OpenAPI.model_validate(document(routes("/api/v2/config/ui")))
    with pytest.raises(ValueError, match="/api/v1/"):
        discover(api, 1)


def collection_routes(name: str, properties: dict[str, object]) -> dict[str, object]:
    path = f"/api/v1/{name}"
    model = {"type": "object", "properties": {"name": {"type": "string"}, **properties}}
    response = {"schema": {"type": "array", "items": model}}
    return {
        path: {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {"application/json": response},
                    }
                }
            },
            "post": {
                "requestBody": {"content": {"application/json": {"schema": model}}},
                "responses": {},
            },
        },
        path + "/schema": {"get": {"responses": {}}},
    }


def test_profiles_use_named_choices() -> None:
    item = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "allowed": {"type": "boolean"},
            "minSize": {"type": "number"},
        },
    }
    paths = collection_routes(
        "qualityprofile",
        {"items": {"type": "array", "items": item}, "cutoff": {"type": "integer"}},
    )
    model = collections(OpenAPI.model_validate(document(paths)), 1)["qualityprofile"]
    assert model["template"] == "/api/v1/qualityprofile/schema"
    fields = model["settings"]["properties"]
    assert isinstance(fields, dict)
    assert fields["cutoff"]["type"] == "string"
    assert set(fields["items"]["items"]["properties"]) == {"name", "allowed", "minSize"}


def test_provider_fields_are_keyed_by_name() -> None:
    paths = collection_routes(
        "indexer",
        {
            "implementation": {"type": "string"},
            "fields": {"type": "array", "items": {"type": "object"}},
            "tags": {"type": "array", "items": {"type": "integer"}},
            "supportsSearch": {"type": "boolean"},
        },
    )
    resource = collections(OpenAPI.model_validate(document(paths)), 1)["indexer"]
    assert resource["template"] == "/api/v1/indexer/schema"
    assert resource["references"]["tagNames"] == {
        "resource": "tag",
        "field": "tags",
        "many": True,
    }
    fields = resource["settings"]["properties"]
    assert isinstance(fields, dict)
    assert "supportsSearch" not in fields
    assert fields["fields"]["type"] == "object"
    assert fields["secretFiles"]["additionalProperties"]["pattern"] == "^/"


def test_format_choices_and_scores() -> None:
    item = {
        "type": "object",
        "properties": {
            "implementation": {"type": "string"},
            "negate": {"type": "boolean"},
            "score": {"type": "integer", "format": "int32"},
        },
    }
    array = {"type": "array", "items": item}
    paths = collection_routes("customformat", {"specifications": array})
    paths.update(collection_routes("qualityprofile", {"formatItems": array}))
    resources = collections(OpenAPI.model_validate(document(paths)), 1)
    formats = resources["customformat"]["settings"]["properties"]
    profiles = resources["qualityprofile"]["settings"]["properties"]
    assert isinstance(formats, dict) and isinstance(profiles, dict)
    rules = formats["specifications"]["additionalProperties"]
    assert set(rules["properties"]) == {"implementation", "negate", "fields"}
    assert profiles["scores"]["additionalProperties"]["type"] == "integer"
    assert resources["qualityprofile"]["requires"] == {"scores": "customformat"}


def test_collection_candidates_include_creates_and_updates() -> None:
    paths = collection_routes("create", {}) | routes("/api/v1/update")
    paths.update(routes("/api/v1/config/ui"))
    paths.update(routes("/api/v2/other"))
    paths["/api/v1/status"] = {"get": {"responses": {}}}
    assert writable_collections(OpenAPI.model_validate(document(paths)), 1) == {
        "create",
        "update",
    }


def test_unknown_writable_collection_requires_a_decision() -> None:
    paths = collection_routes("newfeature", {}) | collection_routes("movie", {})
    with pytest.raises(
        ValueError, match="Unclassified API v1 collections: newfeature$"
    ):
        collections(OpenAPI.model_validate(document(paths)), 1)


@pytest.mark.parametrize(
    ("wire", "alias", "many"),
    [
        ("indexerId", "indexer", False),
        ("indexerIds", "indexerNames", True),
    ],
)
def test_indexer_references(wire: str, alias: str, many: bool) -> None:
    field = (
        {"type": "array", "items": {"type": "integer"}} if many else {"type": "integer"}
    )
    paths = collection_routes("releaseprofile", {wire: field})
    resource = collections(OpenAPI.model_validate(document(paths)), 1)["releaseprofile"]
    assert resource["references"][alias] == {
        "field": wire,
        "resource": "indexer",
        "many": many,
    }
