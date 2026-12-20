import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.contract import Write
from apinix_schema.model import Collection
from apinix_schema.validation import validate


def test_invalid_operations() -> None:
    response = {"responses": {"204": {"description": "OK"}}}
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {"/rows": {"post": response, "get": response}},
        }
    )
    write: Write = {"method": "POST", "path": "/rows"}
    rows: Collection = {
        "path": "/rows",
        "write": write,
        "identity": "name",
        "pattern": ".+",
        "settings": {},
        "create": False,
        "update": True,
    }
    validate(api, {}, {"rows": rows})
    with pytest.raises(ValueError, match="unknown parameters"):
        write["query"] = {"typo": "name"}
        validate(api, {}, {"rows": rows})
    del write["query"]
    write["project"] = {"name": "typo"}
    with pytest.raises(ValueError, match="unknown source fields"):
        validate(api, {}, {"rows": rows})
    del write["project"]
    rows["keyQuery"] = "unbound"
    with pytest.raises(ValueError, match="unknown parameters"):
        validate(api, {}, {"rows": rows})
    del rows["keyQuery"]
    rows["requires"] = {"key": "missing"}
    with pytest.raises(ValueError, match="unknown reference targets"):
        validate(api, {}, {"rows": rows})
    del rows["requires"]
    rows["create"] = True
    with pytest.raises(ValueError, match="capabilities"):
        validate(api, {}, {"rows": rows})
    rows["create"] = False
    rows["after"] = ["rows"]
    with pytest.raises(ValueError, match="cycle"):
        validate(api, {}, {"rows": rows})
    del rows["after"]
    rows["implementations"] = {"Type": {}}
    with pytest.raises(ValueError, match="missing variant"):
        validate(api, {}, {"rows": rows})
    rows["variant"] = {
        "discriminator": "type",
        "fields": "values",
        "name": "key",
        "value": "data",
    }
    rows["template"] = "/rows"
    with pytest.raises(ValueError, match="invalid variant fields"):
        validate(api, {}, {"rows": rows})
    write["method"] = "PUT"
    with pytest.raises(ValueError, match="Missing PUT"):
        validate(api, {}, {"rows": rows})
    write["path"] = "/missing"
    with pytest.raises(ValueError, match="Missing route"):
        validate(api, {}, {"rows": rows})


def test_path_parameter_must_match_route() -> None:
    path = "/rows/{id}"
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/rows": {"get": {"responses": {}}},
                path: {
                    "put": {
                        "parameters": [
                            {"name": "other", "in": "path", "required": True}
                        ],
                        "responses": {},
                    }
                },
            },
        }
    )
    with pytest.raises(ValueError, match="path bindings"):
        validate(
            api,
            {
                "rows": {
                    "path": "/rows",
                    "settings": {},
                    "write": {"method": "PUT", "path": path},
                }
            },
            {},
        )


def test_grouped_variant_requires_member_identity() -> None:
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Demo", "version": "1"},
            "paths": {"/rows": {"get": {"responses": {}}, "post": {"responses": {}}}},
        }
    )
    row: Collection = {
        "path": "/rows",
        "identity": "key",
        "pattern": ".+",
        "create": True,
        "insert": {"path": "/rows", "method": "POST"},
        "update": False,
        "settings": {
            "properties": {
                "items": {
                    "additionalProperties": {"properties": {"type": {}, "values": {}}}
                }
            }
        },
        "template": "/rows",
        "variant": {
            "group": "items",
            "discriminator": "type",
            "fields": "values",
            "name": "key",
            "value": "data",
        },
        "implementations": {"A": {}},
    }
    with pytest.raises(ValueError, match="variant storage"):
        validate(api, {}, {"rows": row})
    row["variant"]["member"] = "key"
    validate(api, {}, {"rows": row})


def test_child_parameters_apply_to_reads_and_writes() -> None:
    path = "/items/{key}"
    params = [
        {"name": "key", "in": "path", "required": True},
        {"name": "owner", "in": "query", "required": True},
    ]
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/rows": {"get": {"responses": {}}},
                path: {
                    "parameters": params,
                    "get": {"responses": {}},
                    "put": {"responses": {}},
                },
            },
        }
    )
    row: Collection = {
        "path": "/rows",
        "identity": "key",
        "pattern": ".+",
        "create": False,
        "update": True,
        "settings": {"properties": {"items": {}}},
        "children": {"items": {"path": path, "method": "PUT", "parentQuery": "owner"}},
    }
    validate(api, {}, {"rows": row})
    row["children"]["items"]["groupQuery"] = "owner"
    with pytest.raises(ValueError, match="conflicting child"):
        validate(api, {}, {"rows": row})


def test_named_store_still_requires_valid_query_bindings() -> None:
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/settings/{key}": {
                    "parameters": [{"name": "key", "in": "path", "required": True}],
                    "get": {"responses": {}},
                    "post": {"responses": {}},
                }
            },
        }
    )
    path = "/settings/fonts"
    write: Write = {"path": path, "method": "POST"}
    validate(api, {"fonts": {"settings": {}, "path": path, "write": write}}, {})
    write["constants"] = {"typo": "1"}
    with pytest.raises(ValueError, match="unknown parameters"):
        validate(api, {"fonts": {"settings": {}, "path": path, "write": write}}, {})
