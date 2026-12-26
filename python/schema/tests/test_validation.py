from typing import TYPE_CHECKING, cast

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.validation import validate

if TYPE_CHECKING:
    from apinix_core.contract import Write
    from apinix_core.model import Collection


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        (
            {"write": {"method": "POST", "path": "/rows", "query": {"typo": "name"}}},
            "unknown parameters",
        ),
        (
            {"write": {"method": "POST", "path": "/rows", "project": {"name": "typo"}}},
            "unknown source fields",
        ),
        (
            {"write": {"method": "POST", "path": "/rows", "project": {"typo": "name"}}},
            "unknown request fields",
        ),
        ({"write": {"method": "PUT", "path": "/rows"}}, "Missing PUT"),
        ({"write": {"method": "POST", "path": "/missing"}}, "Missing route"),
        ({"kind": "unknown"}, "unsupported handler"),
        ({"templatePath": "/missing"}, "missing template GET"),
        ({"keyQuery": "unbound"}, "unknown parameters"),
        ({"requires": {"key": "missing"}}, "unknown reference targets"),
        ({"create": True}, "capabilities"),
        ({"create": 1}, "bool"),
        (
            {
                "write": {
                    "method": "POST",
                    "path": "/rows",
                    "project": {},
                    "body": "name",
                }
            },
            "ambiguous request body",
        ),
        (
            {
                "write": {
                    "method": "POST",
                    "path": "/rows",
                    "query": {"q": "name"},
                    "constants": {"q": "fixed"},
                }
            },
            "duplicate query binding",
        ),
        ({"after": ["rows"]}, "cycle"),
        ({"fieldsByImplementation": {"Type": {}}}, "missing fieldLayout"),
        (
            {
                "fieldsByImplementation": {"Type": {}},
                "fieldLayout": {
                    "selector": "type",
                    "fields": "values",
                    "name": "key",
                    "value": "data",
                },
                "templatePath": "/rows",
            },
            "unknown or duplicate fieldLayout keys",
        ),
    ],
)
def test_invalid_operations(changes: dict[str, object], error: str) -> None:
    response = {"responses": {"204": {"description": "OK"}}}
    body = {
        "content": {
            "application/json": {
                "schema": {"type": "object", "properties": {"name": {"type": "string"}}}
            }
        }
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/rows": {"post": response | {"requestBody": body}, "get": response}
            },
        }
    )
    rows: Collection = {
        "path": "/rows",
        "write": {"method": "POST", "path": "/rows"},
        "identity": "name",
        "pattern": ".+",
        "settings": {},
        "create": False,
        "update": True,
    }
    with pytest.raises(ValueError, match=error):
        validate(api, {}, {"rows": cast("Collection", dict(rows) | changes)})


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


def test_grouped_layout_requires_member_identity() -> None:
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
        "templatePath": "/rows",
        "fieldLayout": {
            "group": "items",
            "selector": "type",
            "fields": "values",
            "name": "key",
            "value": "data",
        },
        "fieldsByImplementation": {"A": {}},
    }
    with pytest.raises(ValueError, match="group/member pair"):
        validate(api, {}, {"rows": row})
    row["fieldLayout"]["member"] = "key"
    validate(api, {}, {"rows": row})
    row["fieldLayout"]["secrets"] = "files"
    with pytest.raises(ValueError, match="grouped credentials"):
        validate(api, {}, {"rows": row})
    del row["fieldLayout"]["secrets"]
    del row["templatePath"]
    with pytest.raises(ValueError, match="missing template"):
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
