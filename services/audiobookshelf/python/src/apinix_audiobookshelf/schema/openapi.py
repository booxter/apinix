"""Project the registered Audiobookshelf operations over its bundled document."""

import argparse
import json
import re
from pathlib import Path

from apinix_schema.components import Schema, mapping

from .models import enrich


def operation(route: Schema, path: str) -> Schema:
    return {
        "x-apinix-source": route,
        "parameters": [
            {"name": key, "in": "path", "required": True, "schema": {"type": "string"}}
            for key in re.findall(r"\{(\w+)\}", path)
        ],
        "responses": {"default": {"description": "Undocumented response"}},
    }


def registered(routes: Schema) -> dict[str, Schema]:
    result: dict[str, Schema] = {}
    for key, origin in routes.items():
        method, raw = key.split()
        path = re.sub(r":(\w+)", r"{\1}", raw.removesuffix("?"))
        paths = [path]
        if raw.endswith("?"):
            paths.append(path.rsplit("/", 1)[0])
        for entry in paths:
            methods = result.setdefault(entry, {})
            if method.lower() in methods:
                raise ValueError(f"Duplicate operation {method} {entry}")
            methods[method.lower()] = mapping(origin)
    return result


def discover(source: Path) -> Schema:
    api = mapping(json.loads((source / "openapi.json").read_bytes()))
    published = mapping(api["paths"])
    routes = registered(mapping(json.loads((source / "routes.json").read_bytes())))
    paths: dict[str, Schema] = {}
    for path, methods in routes.items():
        original = mapping(published.get(path, {}))
        target = paths[path] = {}
        if "parameters" in original:
            target["parameters"] = original["parameters"]
        for method, route in methods.items():
            target[method] = original.get(method) or operation(mapping(route), path)
    # Follow the mounted verbs, including the author image route (TODO.md).
    api["paths"] = paths
    api["info"] = {
        "title": "Audiobookshelf (discovered)",
        "version": source.name,
        "description": (
            "Apinix combines the bundled specification with registered API routes "
            "and setup handlers. Undocumented inputs and responses may be incomplete."
        ),
    }
    models = mapping(json.loads((source / "models.json").read_bytes()))
    enrich(paths, mapping(mapping(api["components"])["schemas"]), models)
    return api


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(discover(args.source), indent=2) + "\n")
