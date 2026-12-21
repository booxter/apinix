from collections.abc import Iterator
from dataclasses import dataclass

from openapi_pydantic.v3.v3_0 import (
    DataType,
    OpenAPI,
    Operation,
    PathItem,
    Reference,
    RequestBody,
    Response,
    Schema,
)

from apinix_core.contract import Write

from .fields import properties as fields_of
from .fields import secret


def write_operation(route: PathItem, write: Write) -> Operation:
    methods = {"PUT": route.put, "POST": route.post, "PATCH": route.patch}
    operation = methods[write["method"]]
    if not operation:
        raise ValueError(f"Missing {write['method']} {write['path']}")
    return operation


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


def wrapped_schema(model: Schema) -> Schema | Reference | None:
    """Support a single wrapped model with annotations, never guess a union."""
    if model.oneOf or model.anyOf:
        raise ValueError("Unsupported OpenAPI union")
    if not model.allOf:
        return None
    if len(model.allOf) != 1 or model.properties or model.required:
        raise ValueError("Unsupported OpenAPI allOf composition")
    return model.allOf[0]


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
        model = resolve(api, Reference.model_validate(value))
        if ref in parents:
            # Nix options form a finite tree. Keep the recursive edge open
            # and let the server validate deeper entries.
            return {"type": "object"} if model.type == DataType.OBJECT else {}
        return inline_references(api, normalize(model), (*parents, ref))

    return {key: inline_references(api, item, parents) for key, item in value.items()}


@dataclass(frozen=True)
class RequestFields:
    api: OpenAPI
    secrets: frozenset[tuple[str, str]] = frozenset()

    def supports(self, read: str, *writes: Write) -> bool:
        """Require the complete read/write pair before offering a resource."""
        route = self.api.paths.get(read)
        if not route or not route.get:
            return False
        for write in writes:
            target = self.api.paths.get(write["path"])
            if not target or not getattr(target, write["method"].lower()):
                return False
        return True

    def field(
        self, definition: Schema | Reference, parents: tuple[str, ...] = ()
    ) -> dict[str, object]:
        if isinstance(definition, Reference):
            if definition.ref in parents:
                raise ValueError(f"Recursive settings schema: {definition.ref}")
            parents = (*parents, definition.ref)
        model = resolve(self.api, definition)
        if (base := wrapped_schema(model)) is not None:
            result = self.field(base, parents)
            annotations = normalize(model)
            annotations.pop("allOf")
            for key, value in annotations.items():
                if key in result and key != "description" and result[key] != value:
                    raise ValueError(f"Conflicting allOf attribute: {key}")
                result[key] = value
            return result

        result = normalize(model)
        if model.properties:
            result.update(self.object_fields(definition, parents))
        if isinstance(model.items, (Schema, Reference)):
            result["items"] = self.field(model.items, parents)
        return result

    def object_fields(
        self, definition: Schema | Reference, parents: tuple[str, ...]
    ) -> dict[str, object]:
        model = resolve(self.api, definition)
        result: dict[str, object] = {}
        result["additionalProperties"] = False
        properties: dict[str, object] = {}
        required = []
        for name, child in writable_properties(self.api, model):
            field = self.field(child, parents)
            private = (
                field.get("format") == "password" or field.get("x-sensitive") is True
            )
            key = name + "File" if private else name
            if key in properties:
                raise ValueError(f"Duplicate configuration field: {key}")
            properties[key] = secret(name) if private else field
            if name in (model.required or []):
                required.append(key)
        if model.required:
            result["required"] = required
        result["properties"] = properties
        if isinstance(definition, Reference):
            component = definition.ref.rsplit("/", 1)[1]
            for owner, path in sorted(self.secrets):
                if owner == component:
                    protect(result, path)
        return result

    def component(self, name: str) -> dict[str, object]:
        return self.field(
            Reference.model_validate({"$ref": f"#/components/schemas/{name}"})
        )

    def request_model(self, write: Write) -> Schema:
        route = self.api.paths[write["path"]]
        return request_schema(self.api, write_operation(route, write))

    def request(self, write: Write) -> dict[str, object]:
        return self.field(self.request_model(write))

    def replacement(self, write: Write) -> Write:
        """Keep read-only fields from a GET out of a replacement body."""
        model = self.request_model(write)
        omitted = [
            name
            for name, field in (model.properties or {}).items()
            if resolve(self.api, field).readOnly
        ]
        if omitted:
            return Write(**write, omit=omitted)
        return write

    def creation_fields(self, path: str, *provided: str) -> list[str]:
        """Return required POST fields excluding adapter-supplied identities."""
        model = self.request({"path": path, "method": "POST"})
        required = model.get("required", [])
        if not isinstance(required, list):
            raise TypeError(f"Invalid required fields for {path}")
        return [name for name in required if name not in provided]

    def posted(self, path: str) -> dict[str, object]:
        result = self.request({"path": path, "method": "POST"})
        result.pop("required", None)
        return result


def protect(model: dict[str, object], path: str) -> None:
    """Annotate a credential inside an object or a list of objects."""
    name, _, rest = path.partition(".")
    fields = fields_of(model)
    if rest:
        nested = fields[name]
        item = nested.get("items", nested)
        if not isinstance(item, dict):
            raise TypeError(f"Invalid credential path: {path}")
        protect(item, rest)
        return

    key = name + "File"
    if key in fields:
        raise ValueError(f"Duplicate configuration field: {key}")
    fields.pop(name)
    fields[key] = secret(name)
    required = model.get("required")
    if isinstance(required, list) and name in required:
        required[required.index(name)] = key
