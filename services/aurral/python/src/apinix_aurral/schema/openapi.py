"""Build an OpenAPI document from Aurral's captured routes."""

import argparse
import json
import re
from pathlib import Path

from apinix_schema.components import Schema, mapping
from apinix_schema.fields import properties

from . import express, hono
from .routes import Response

ROUTERS = {"express": express, "hono": hono}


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


def discover(source: Path, version: str, implementation: str) -> Schema:
    router = ROUTERS[implementation]
    routes = router.routes(source)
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
                "router": route["handler"],
                "operation": key,
            },
            "parameters": parameters(path, inputs),
            "responses": responses(route["responses"]),
        }
        if "json" in inputs:
            operation["requestBody"] = content(project(inputs["json"]))
        methods[method.lower()] = operation
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Aurral (discovered)",
            "version": version,
            "description": router.DESCRIPTION,
        },
        "servers": [{"url": "/api"}],
        "paths": paths,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--implementation", required=True, choices=sorted(ROUTERS))
    args = parser.parse_args()
    api = discover(args.source, args.version, args.implementation)
    args.output.write_text(json.dumps(api, indent=2) + "\n")
