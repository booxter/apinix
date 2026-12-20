from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.openapi import inline_references, writable_fields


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
