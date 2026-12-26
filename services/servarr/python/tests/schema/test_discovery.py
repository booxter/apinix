import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_servarr.schema import discover_templates, extract
from apinix_servarr.schema.collections import collections
from apinix_servarr.schema.discovery import (
    discover,
    writable_collections,
)
from apinix_servarr.schema.openapi import annotate


def routes(path: str, model: str = "Settings") -> dict[str, object]:
    request = {"schema": {"$ref": f"#/components/schemas/{model}"}}
    return {
        path: {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {"application/json": request},
                    }
                }
            }
        },
        path + "/{id}": {
            "parameters": [
                {
                    "name": "id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "integer"},
                }
            ],
            "put": {
                "requestBody": {"content": {"application/json": request}},
                "responses": {},
            },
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


def test_versioned_settings() -> None:
    result = extract(
        OpenAPI.model_validate(document(routes("/api/v1/config/ui"))),
        "7",
        1,
    )
    newer = extract(
        OpenAPI.model_validate(document(routes("/api/v2/settings/ui"))),
        "7",
        2,
    )
    assert isinstance(result["sections"], dict)
    assert isinstance(newer["sections"], dict)
    assert result["version"] == newer["version"] == "7"
    assert result["sections"]["ui"]["identifierType"] == "integer"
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
        path + "/schema": {
            "get": {
                "responses": {
                    "200": {
                        "description": "Template",
                        "content": {"application/json": {}},
                    }
                }
            }
        },
    }


@pytest.mark.parametrize(
    ("collection", "identity", "field"),
    [
        ("exclusions", "tmdbId", "description"),
        ("indexerproxy", "name", "onHealthIssue"),
        ("qualitydefinition", "quality", "weight"),
        ("rootfolder", "path", "freeSpace"),
        ("languageprofile", "name", "upgradeAllowed"),
        ("delayprofile", "tags", "torrentDelay"),
    ],
)
def test_writable_properties_keep_upstream_constraints(
    collection: str, identity: str, field: str
) -> None:
    constraint = {"type": "integer", "minimum": -3, "maximum": 8}
    source: dict[str, object] = {
        identity: {"type": "string"},
        "order": {"type": "integer"},
        field: constraint,
        "future": {"type": "string", "pattern": "^[a-z]$"},
        "readOnly": {"type": "string", "readOnly": True},
        "implementation": {"type": "string"},
        "fields": {"type": "array", "items": {"type": "object"}},
    }
    paths = collection_routes(collection, source)
    path = f"/api/v1/{collection}"
    route = paths[path]
    assert isinstance(route, dict)
    paths[path + "/{id}"] = {"put": route.pop("post")}
    api = OpenAPI.model_validate(document(paths))
    result = collections(api, 1)[collection]
    fields = result["settings"]["properties"]
    assert isinstance(fields, dict)
    assert fields[field] == constraint
    assert fields["future"] == source["future"]
    assert "readOnly" not in fields
    assert result["pattern"] == ".+"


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
    assert model["templatePath"] == "/api/v1/qualityprofile/schema"
    fields = model["settings"]["properties"]
    assert isinstance(fields, dict)
    assert fields["cutoff"]["type"] == "string"
    assert set(fields["items"]["items"]["properties"]) == {"name", "allowed", "minSize"}

    template = {
        "items": [
            {"quality": {"id": 1, "name": "Standard"}},
            {"name": "HD", "items": [{"quality": {"name": "Bluray"}}]},
        ]
    }
    api = document(paths)
    annotate(api, {"/api/v1/qualityprofile/schema": template})
    discover_templates(OpenAPI.model_validate(api), 1, {"qualityprofile": model})
    assert model["choices"] == {"items": ["Standard", "HD"]}


def test_classify_every_template() -> None:
    route: dict[str, object] = {"get": {"responses": {}}}
    paths: dict[str, object] = {
        "/api/v1/new/schema": route,
        "/api/v2/other/schema": route,
    }
    api = OpenAPI.model_validate(document(paths))
    with pytest.raises(ValueError, match="/api/v1/new/schema"):
        discover_templates(api, 1, {})


def test_delay_template_keeps_order_and_omits_defaults() -> None:
    paths = collection_routes(
        "delayprofile",
        {
            "tags": {"type": "array", "items": {"type": "integer"}},
            "order": {"type": "integer"},
        },
    )
    api = OpenAPI.model_validate(document(paths))
    resources = collections(api, 1)
    items = [
        {"name": "One", "protocol": "First"},
        {"name": "Two", "protocol": "Second"},
    ]
    contract = document(paths)
    annotate(
        contract,
        {
            "/api/v1/delayprofile/schema": {
                "items": [item | {"delay": 7} for item in items]
            }
        },
    )
    discover_templates(OpenAPI.model_validate(contract), 1, resources)
    assert resources["delayprofile"]["examples"]["items"] == items


def test_provider_fields_are_keyed_by_name() -> None:
    paths = collection_routes(
        "indexer",
        {
            "implementation": {"type": "string"},
            "fields": {"type": "array", "items": {"type": "object"}},
            "tags": {"type": "array", "items": {"type": "integer"}},
            "supportsSearch": {"type": "boolean"},
            "status": {"type": "string", "readOnly": True},
        },
    )
    resource = collections(OpenAPI.model_validate(document(paths)), 1)["indexer"]
    assert resource["templatePath"] == "/api/v1/indexer/schema"
    assert resource["references"]["tagNames"] == {
        "resource": "tag",
        "field": "tags",
        "many": True,
    }
    fields = resource["settings"]["properties"]
    assert isinstance(fields, dict)
    assert fields["supportsSearch"] == {"type": "boolean"}
    assert "status" not in fields
    assert fields["fields"]["type"] == "object"
    assert fields["secretFiles"]["additionalProperties"]["pattern"] == "^/"


def test_release_profile_preserves_unspecified_and_explicit_types() -> None:
    fields: dict[str, object] = {
        "required": {},
        "ignored": {"type": "string", "minLength": 2},
    }
    paths = collection_routes("releaseprofile", fields)
    resource = collections(OpenAPI.model_validate(document(paths)), 1)["releaseprofile"]
    assert resource["settings"]["properties"] == fields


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
    assert isinstance(formats, dict)
    assert isinstance(profiles, dict)
    rules = formats["specifications"]["additionalProperties"]
    assert set(rules["properties"]) == {"implementation", "negate", "fields", "score"}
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
        ValueError, match=r"Unclassified API v1 collections: newfeature$"
    ):
        collections(OpenAPI.model_validate(document(paths)), 1)


@pytest.mark.parametrize(
    ("wire", "alias", "many"),
    [
        ("indexerId", "indexer", False),
        ("indexerIds", "indexerNames", True),
    ],
)
def test_indexer_references(wire: str, alias: str, *, many: bool) -> None:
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
