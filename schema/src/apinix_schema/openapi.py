from openapi_pydantic.v3.v3_0 import DataType, OpenAPI, Reference, RequestBody, Schema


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


def settings_model(api: OpenAPI, path: str) -> Schema:
    read = api.paths.get(path)
    if not read or not read.get:
        raise ValueError(f"Missing GET {path}")

    update_path = path + "/{id}"
    update = api.paths.get(update_path)
    if not update or not update.put:
        raise ValueError(f"Missing PUT {update_path}")

    body = update.put.requestBody
    if not isinstance(body, RequestBody):
        raise TypeError(f"Expected an inline request body for PUT {update_path}")

    media = body.content.get("application/json")
    if not media or not media.media_type_schema:
        raise ValueError(f"Missing JSON request schema for PUT {update_path}")

    model = resolve(api, media.media_type_schema)
    if model.type != DataType.OBJECT or not model.properties:
        raise ValueError(f"Expected a settings object for PUT {update_path}")
    return model


def normalize(field: Schema) -> dict[str, object]:
    # Null means unmanaged in Nix and never appears in the manifest.
    result = field.model_dump(by_alias=True, exclude_unset=True, exclude={"nullable"})
    if field.schema_format == "int32":
        result.setdefault("minimum", -(2**31))
        result.setdefault("maximum", 2**31 - 1)
    return result


def extract(api: OpenAPI, path: str) -> dict[str, object]:
    model = settings_model(api, path)
    properties = {}
    for name, definition in (model.properties or {}).items():
        # The live ID selects the PUT target and must survive the merge.
        if name == "id":
            continue

        field = resolve(api, definition)
        if not field.readOnly:
            properties[name] = normalize(field)

    return {"type": "object", "properties": properties, "additionalProperties": False}
