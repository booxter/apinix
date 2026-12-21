import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.contract import Write
from apinix_core.model import Section
from apinix_schema.fields import properties
from apinix_schema.openapi import RequestFields, inline_references, writable_fields
from apinix_schema.resources import collection, identify, paired_settings


def test_paired_settings_use_wire_keys_for_insert() -> None:
    def operation(*keys: str) -> dict[str, object]:
        schema = {
            "type": "object",
            "properties": {
                key: {"type": "string", "format": "password"}
                if key == "token"
                else {"type": "string"}
                for key in keys
            },
            "required": list(keys),
        }
        body = {"content": {"application/json": {"schema": schema}}}
        return {"requestBody": body, "responses": {}}

    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.3",
            "info": {"title": "Example", "version": "1"},
            "paths": {
                "/accounts": {"post": operation("name", "initial", "shared")},
                "/accounts/{id}": {"patch": operation("shared", "token")},
            },
        }
    )
    insert = Write(method="POST", path="/accounts")
    update = Write(method="PATCH", path="/accounts/{id}")
    result = paired_settings(RequestFields(api), insert, update, identity="name")
    assert insert["omit"] == ["token"]
    assert result["onCreate"] == {"required": ["initial", "shared"]}
    options = properties(result)
    assert set(options) == {"initial", "shared", "tokenFile"}
    assert options["initial"]["createOnly"]
    assert "createOnly" not in options["shared"]


def test_operation_parameters_override_path_defaults() -> None:
    query = {"name": "mode", "in": "query", "schema": {"type": "string"}}
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.3",
            "info": {"title": "Example", "version": "1"},
            "components": {
                "parameters": {
                    "Mode": query | {"schema": {"type": "string", "enum": ["auto"]}}
                }
            },
            "paths": {
                "/settings": {
                    "parameters": [query],
                    "post": {
                        "responses": {},
                        "parameters": [{"$ref": "#/components/parameters/Mode"}],
                    },
                }
            },
        }
    )
    fields = RequestFields(api)
    write = Write(method="POST", path="/settings")
    assert fields.parameter(write, "query", "mode")["enum"] == ["auto"]
    with pytest.raises(ValueError, match="Missing path parameter"):
        fields.parameter(write, "path", "mode")


def test_ambiguous_envelope_requires_explicit_selection() -> None:
    row = {"type": "object", "properties": {"id": {"type": "string"}}}
    array = {"type": "array", "items": row}
    schema = {"type": "object", "properties": {"records": array, "other": array}}
    response = {
        "description": "List",
        "content": {"application/json": {"schema": schema}},
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.3",
            "info": {"title": "Example", "version": "1"},
            "paths": {"/list": {"get": {"responses": {"200": response}}}},
        }
    )
    resource = collection("/list", "id", {})
    with pytest.raises(ValueError, match="envelope"):
        identify(api, {}, {"items": resource})
    resource["envelope"] = "other"
    identify(api, {}, {"items": resource})
    assert resource["identifierType"] == "string"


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
