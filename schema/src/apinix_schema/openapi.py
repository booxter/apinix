from collections.abc import Iterator
from dataclasses import dataclass

from openapi_pydantic.v3.v3_0 import (
    DataType,
    OpenAPI,
    Operation,
    Reference,
    RequestBody,
    Response,
    Schema,
)


def resolve(api: OpenAPI, model: Schema | Reference) -> Schema:
    if isinstance(model, Schema):
        return model

    prefix = "#/components/schemas/"
    if not model.ref.startswith(prefix):
        raise ValueError(f"Expected a local schema reference, got {model.ref}")

    components = api.components
    schemas = components.schemas if components else None
    target = (schemas or {}).get(model.ref.removeprefix(prefix))
    if not isinstance(target, Schema):
        raise TypeError(f"Cannot resolve schema {model.ref}")
    return target


def response_model(api: OpenAPI, operation: Operation) -> Schema:
    response = operation.responses.get("200")
    if not isinstance(response, Response):
        raise TypeError("Expected an inline collection response")

    media = (response.content or {}).get("application/json")
    if not media or not media.media_type_schema:
        raise ValueError("Missing JSON collection schema")

    return resolve(api, media.media_type_schema)


def array_item(api: OpenAPI, model: Schema) -> Schema:
    if model.type != DataType.ARRAY or not isinstance(model.items, (Schema, Reference)):
        raise ValueError("Expected an array of resources")
    return resolve(api, model.items)


def request_schema(api: OpenAPI, operation: Operation) -> Schema:
    body = operation.requestBody
    if not isinstance(body, RequestBody):
        raise TypeError("Expected an inline request body")

    media = body.content.get("application/json")
    if not media or not media.media_type_schema:
        raise ValueError("Missing JSON request schema")

    return resolve(api, media.media_type_schema)


def request_model(api: OpenAPI, operation: Operation) -> Schema:
    model = request_schema(api, operation)
    if model.type != DataType.OBJECT:
        raise ValueError("Expected a settings object")
    return model


def normalize(field: Schema) -> dict[str, object]:
    # Null means unmanaged in Nix and never appears in the manifest.
    result = field.model_dump(by_alias=True, exclude_unset=True, exclude={"nullable"})
    if field.schema_format == "int32":
        result.setdefault("minimum", -(2**31))
        result.setdefault("maximum", 2**31 - 1)
    return result


def writable_properties(
    api: OpenAPI, model: Schema
) -> Iterator[tuple[str, Schema | Reference]]:
    for name, definition in (model.properties or {}).items():
        field = resolve(api, definition)
        if not field.readOnly:
            yield name, definition


def writable_fields(api: OpenAPI, operation: Operation) -> dict[str, dict[str, object]]:
    model = request_model(api, operation)
    # Recursive models need adapter projections before expanding their references.
    return {
        name: normalize(resolve(api, field))
        for name, field in writable_properties(api, model)
    }


def inline_references(
    api: OpenAPI, value: object, parents: tuple[str, ...] = ()
) -> object:
    """Expand remaining references after adapters have replaced recursive models."""
    if isinstance(value, list):
        return [inline_references(api, item, parents) for item in value]
    if not isinstance(value, dict):
        return value

    ref = value.get("$ref")
    if isinstance(ref, str):
        if ref in parents:
            raise ValueError(f"Recursive settings schema: {ref}")
        model = resolve(api, Reference.model_validate(value))
        return inline_references(api, normalize(model), (*parents, ref))

    return {key: inline_references(api, item, parents) for key, item in value.items()}


@dataclass(frozen=True)
class RequestFields:
    api: OpenAPI
    secrets: frozenset[str] = frozenset()

    def field(
        self, definition: Schema | Reference, parents: tuple[str, ...] = ()
    ) -> dict[str, object]:
        if isinstance(definition, Reference):
            if definition.ref in parents:
                raise ValueError(f"Recursive settings schema: {definition.ref}")
            parents = (*parents, definition.ref)
        model = resolve(self.api, definition)
        if model.allOf:
            # Swashbuckle wraps a reference to attach a field description.
            (base,) = model.allOf
            result = self.field(base, parents)
            if model.description:
                result["description"] = model.description
            return result

        result = normalize(model)
        if model.properties:
            result["additionalProperties"] = False
            properties: dict[str, object] = {}
            for name, child in writable_properties(self.api, model):
                if name in self.secrets:
                    properties[name + "File"] = {
                        "type": "string",
                        "pattern": "^/",
                        "secretFor": name,
                        "description": f"Absolute path to a file containing {name}.",
                    }
                else:
                    properties[name] = self.field(child, parents)
            if model.required:
                result["required"] = [
                    key + "File" if key in self.secrets else key
                    for key in model.required
                    if key in properties or key + "File" in properties
                ]
            result["properties"] = properties
        if isinstance(model.items, (Schema, Reference)):
            result["items"] = self.field(model.items, parents)
        return result

    def component(self, name: str) -> dict[str, object]:
        return self.field(
            Reference.model_validate({"$ref": f"#/components/schemas/{name}"})
        )

    def posted(self, path: str) -> dict[str, object]:
        operation = self.api.paths[path].post
        if not operation:
            raise ValueError(f"{path}: missing POST")
        # Only the complete request needs every required field.
        result = self.field(request_schema(self.api, operation))
        result.pop("required", None)
        return result
