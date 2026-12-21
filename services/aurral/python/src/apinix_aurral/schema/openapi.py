"""Build an OpenAPI document from Aurral's captured routes."""

import re
from copy import deepcopy
from pathlib import Path

from apinix_schema.components import Schema, mapping
from apinix_schema.enrich import request
from apinix_schema.fields import properties

from .plugins import plugin_schemas
from .registry import enrich
from .routes import Response, read_routes

DESCRIPTION = (
    "Apinix reads Aurral's Hono routes, TypeScript types and Valibot "
    "validators. Untyped fields and checks inside handlers may be missing."
)


def union(items: list[Schema]) -> Schema:
    distinct: list[Schema] = []
    for item in items:
        if item not in distinct:
            distinct.append(item)
    if len(distinct) == 1:
        return distinct[0]
    return {"anyOf": distinct}


def project(model: Schema) -> Schema:
    """Convert JSON Schema literals and null unions to OpenAPI 3.0."""
    if "const" in model:
        return {"enum": [model["const"]]}
    if model.get("type") == "null":
        return {"nullable": True, "enum": [None]}
    variants = model.get("anyOf")
    if isinstance(variants, list):
        others = [item for item in variants if item != {"type": "null"}]
        result = union([project(item) for item in others])
        if len(others) != len(variants):
            result["nullable"] = True
        return result
    result = model.copy()
    if "properties" in model:
        result["properties"] = {
            name: project(value) for name, value in properties(model).items()
        }
    for key in ("items", "additionalProperties"):
        if isinstance(model.get(key), dict):
            result[key] = project(mapping(model[key]))
    return result


def content(model: Schema) -> Schema:
    return {"content": {"application/json": {"schema": model}}}


def responses(entries: list[Response]) -> Schema:
    groups: dict[str, list[Schema]] = {}
    for entry in entries:
        group = groups.setdefault(str(entry["status"]), [])
        if "output" in entry:
            group.append(project(entry["output"]))
    return {
        status: {"description": f"Response ({status})"}
        | (content(union(models)) if models else {})
        for status, models in groups.items()
    }


def parameters(path: str, inputs: dict[str, Schema]) -> list[Schema]:
    path_fields = properties(inputs.get("param", {}))
    query = inputs.get("query", {})
    required = query.get("required", [])
    return [
        {
            "in": "path",
            "name": name,
            "required": True,
            "schema": project(path_fields.get(name, {"type": "string"})),
        }
        for name in re.findall(r"\{(\w+)\}", path)
    ] + [
        {
            "in": "query",
            "name": name,
            "required": isinstance(required, list) and name in required,
            "schema": project(model),
        }
        for name, model in properties(query).items()
    ]


def plugin_routes(paths: dict[str, Schema], plugins: dict[str, Schema]) -> None:
    for name in plugins:
        path = f"/plugins/{name}"
        if path in paths or not re.fullmatch(r"[\w-]+", name):
            raise ValueError(f"Invalid or conflicting plugin path: {path}")
        route = deepcopy(paths["/plugins/{id}"])
        for method in route.values():
            operation = mapping(method)
            params = operation["parameters"]
            if not isinstance(params, list):
                raise TypeError("Expected plugin route parameters")
            operation["parameters"] = [p for p in params if p["in"] != "path"]
        paths[path] = route
        model = request(paths, path, "put")
        properties(model)["settings"] = {"$ref": f"#/components/schemas/Plugin.{name}"}


def discover(source: Path) -> Schema:
    routes = read_routes(source)
    paths: dict[str, Schema] = {}
    for key, route in routes.items():
        method, raw = key.split(" ")
        path = re.sub(r":(\w+)(?:\{[^}]+\})?", r"{\1}", raw)
        methods = paths.setdefault(path, {})
        if method.lower() in methods:
            raise ValueError(f"Duplicate route {key}")
        inputs = route["input"]
        operation: Schema = {
            "x-apinix-source": {
                "router": "backend/routes/api.ts",
                "operation": key,
            },
            "parameters": parameters(path, inputs),
            "responses": responses(route["responses"]),
        }
        if "json" in inputs:
            operation["requestBody"] = content(project(inputs["json"]))
        methods[method.lower()] = operation
    enrich(paths, source)
    plugins = plugin_schemas(source)
    plugin_routes(paths, plugins)
    mapping(paths["/plugins/{id}"]["put"])["x-apinix-plugin-settings"] = {
        name: {"$ref": f"#/components/schemas/Plugin.{name}"} for name in plugins
    }
    return {
        "components": {
            "schemas": {f"Plugin.{name}": model for name, model in plugins.items()}
        },
        "openapi": "3.0.3",
        "info": {
            "title": "Aurral (discovered)",
            "version": source.name,
            "description": DESCRIPTION,
        },
        "servers": [{"url": "/api"}],
        "paths": paths,
    }
