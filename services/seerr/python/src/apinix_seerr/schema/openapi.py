"""Bind API operations to the settings models returned by Seerr's handlers."""

import argparse
import json
from pathlib import Path

from apinix_schema.components import Components, Schema, mapping


def child(model: Schema, *keys: str) -> Schema:
    for key in keys:
        model = mapping(model[key])
    return model


def bind(body: Schema, model: Schema) -> None:
    media = child(body, "content", "application/json")
    if "schema" not in media:
        raise ValueError("Missing upstream JSON schema")
    media["schema"] = model


def discover(source: Path) -> Schema:
    api = mapping(json.loads((source / "openapi.json").read_bytes()))
    settings = mapping(json.loads((source / "settings.json").read_bytes()))
    definitions = child(settings, "definitions")
    models = Components(
        definitions,
        child(api, "components", "schemas"),
        {"kind": "typescript", "entryPoint": "server/lib/settings/index.ts"},
    )
    fields = child(definitions, "AllSettings", "properties")
    agents = child(fields, "notifications", "properties", "agents", "properties")
    paths = child(api, "paths")

    # These GET handlers return the corresponding settings objects directly.
    # Keep upstream request models separate: persistence does not imply writability.
    resources = {
        name: child(fields, name)
        for name in (
            "main",
            "network",
            "plex",
            "jellyfin",
            "tautulli",
            "radarr",
            "sonarr",
        )
    }
    resources.update(
        {f"notifications/{name}": mapping(model) for name, model in agents.items()}
    )
    for name, model in resources.items():
        response = child(paths, f"/settings/{name}", "get", "responses", "200")
        bind(response, models.project(model))

    for server in ("plex", "jellyfin"):
        response = child(
            paths, f"/settings/{server}/library", "get", "responses", "200"
        )
        bind(response, {"type": "array", "items": models.reference("Library")})

    # The metadata handler consumes the flat MetadataSettings object and
    # returns its fields alongside the provider test results on success.
    metadata = child(paths, "/settings/metadatas")
    model = models.project(child(fields, "metadataSettings"))
    bind(child(metadata, "get", "responses", "200"), model)
    bind(child(metadata, "put", "requestBody"), model)
    bind(child(metadata, "put", "responses", "200"), model)

    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    info["description"] = (
        "Apinix uses Seerr's TypeScript definitions for selected settings responses "
        "and the metadata update body. Look for `x-apinix-source` on generated models. "
        "A field in a response may not be writable. Other operations retain Seerr's "
        "published definitions.\n\n" + str(info.get("description", ""))
    )
    return api


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    document = discover(args.source)
    args.output.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
