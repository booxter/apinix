import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Section
from apinix_schema.fields import properties
from apinix_schema.openapi import RequestFields, inline_references, writable_fields
from apinix_schema.resources import identify


def test_identifier_from_wrapped_post_response() -> None:
    record = {"type": "object", "properties": {"id": {"type": "string"}}}
    wrapper = {"type": "object", "properties": {"settings": record}}
    response = {
        "description": "Current settings",
        "content": {"application/json": {"schema": wrapper}},
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.0",
            "info": {"title": "Example", "version": "1"},
            "paths": {
                "/authorize": {"post": {"responses": {"200": response}}},
                "/settings/{id}": {"patch": {"responses": {}}},
            },
        }
    )
    section = Section(
        path="/authorize",
        readMethod="POST",
        envelope="settings",
        settings={},
        write={"method": "PATCH", "path": "/settings/{id}"},
    )
    identify(api, {"server": section}, {})
    assert section["identifierType"] == "string"


def test_writable_request_properties() -> None:
    body = {
        "schema": {
            "type": "object",
            "properties": {
                "count": {"type": "integer", "format": "int32"},
                "status": {"type": "string", "readOnly": True},
                "mode": {"$ref": "#/components/schemas/Mode"},
            },
        }
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Example", "version": "1"},
            "components": {
                "schemas": {"Mode": {"type": "string", "enum": ["on", "off"]}}
            },
            "paths": {
                "/example": {
                    "post": {
                        "responses": {},
                        "requestBody": {"content": {"application/json": body}},
                    }
                }
            },
        }
    )
    operation = api.paths["/example"].post
    assert operation
    fields = writable_fields(api, operation)
    assert set(fields) == {"count", "mode"}
    assert fields["count"]["minimum"] == -(2**31)
    assert fields["mode"]["enum"] == ["on", "off"]
    nested = {"items": {"$ref": "#/components/schemas/Mode"}}
    assert inline_references(api, nested) == {"items": fields["mode"]}


def test_only_writable_fields_are_required() -> None:
    model = {
        "type": "object",
        "properties": {
            "id": {"type": "integer", "readOnly": True},
            "token": {"type": "string", "format": "password"},
            "name": {"type": "string"},
        },
        "required": ["id", "token", "name"],
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Example", "version": "1"},
            "components": {"schemas": {"Account": model}},
            "paths": {},
        }
    )
    account = RequestFields(api).component("Account")
    assert account["required"] == ["tokenFile", "name"]
    assert set(properties(account)) == {"tokenFile", "name"}


@pytest.mark.parametrize("keyword", ["allOf", "oneOf", "anyOf"])
def test_unsupported_composition_fails_discovery(keyword: str) -> None:
    model = {keyword: [{"type": "string"}, {"type": "integer"}]}
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "components": {"schemas": {"Mixed": model}},
            "paths": {},
        }
    )
    with pytest.raises(ValueError, match="Unsupported OpenAPI"):
        RequestFields(api).component("Mixed")


def test_recursive_request_needs_a_projection() -> None:
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Example", "version": "1"},
            "components": {
                "schemas": {
                    "Node": {
                        "type": "object",
                        "properties": {"child": {"$ref": "#/components/schemas/Node"}},
                    }
                }
            },
            "paths": {},
        }
    )
    nested = inline_references(api, {"$ref": "#/components/schemas/Node"})
    assert properties(nested)["child"] == {"type": "object"}
    with pytest.raises(ValueError, match="Recursive settings"):
        RequestFields(api).component("Node")
