"""Bind API operations to the settings models returned by Seerr's handlers."""

import argparse
import json
from collections.abc import Mapping
from pathlib import Path

from apinix_schema.components import Components, Schema, mapping


def child(model: Schema, *keys: str) -> Schema:
    for key in keys:
        model = mapping(model[key])
    return model


def bind(body: Schema, model: Mapping[str, object]) -> None:
    media = child(body, "content", "application/json")
    if "schema" not in media:
        raise ValueError("Missing upstream JSON schema")
    media["schema"] = model


def capture(source: Path, name: str) -> Schema:
    return mapping(json.loads((source / "models" / f"{name}.json").read_bytes()))


def routes(api: Schema, source: Path) -> None:
    paths = child(api, "paths")
    schemas = child(api, "components", "schemas")

    def types(name: str, file: str) -> Components:
        return Components(
            child(capture(source, name), "definitions"),
            schemas,
            {"kind": "typescript", "entryPoint": f"server/{file}.ts"},
        )

    rules = types(
        "OverrideRuleResultsResponse", "interfaces/api/overrideRuleInterfaces"
    )
    result = rules.reference("OverrideRuleResultsResponse")
    bind(child(paths, "/overrideRule", "get", "responses", "200"), result)
    item = child(schemas, "DiscoveredOverrideRuleResultsResponse", "items")
    inputs = types("inputs", "routes/overrideRule")
    for path, method, symbol in (
        ("/overrideRule", "post", "CreateRule"),
        ("/overrideRule/{ruleId}", "put", "UpdateRule"),
    ):
        operation = child(paths, path, method)
        operation["requestBody"] = {
            "content": {"application/json": {"schema": inputs.reference(symbol)}}
        }
        bind(child(operation, "responses", "200"), item)

    login = types("inputs", "routes/auth").reference("JellyfinLogin")
    body = child(paths, "/auth/jellyfin", "post", "requestBody")
    child(schemas, "DiscoveredJellyfinLogin")["required"] = child(
        body, "content", "application/json", "schema"
    )["required"]
    bind(body, login)

    validator = capture(source, "blocklistAdd")
    validator["x-apinix-source"] = {
        "kind": "zod",
        "entryPoint": "server/routes/blocklist.ts",
        "symbol": "blocklistAdd",
    }
    schemas["DiscoveredBlocklistAdd"] = validator
    bind(
        child(paths, "/blocklist", "post", "requestBody"),
        {"$ref": "#/components/schemas/DiscoveredBlocklistAdd"},
    )

    slider = types("DiscoverSliderType", "constants/discover")
    child(schemas, "DiscoverSlider", "properties")["type"] = slider.reference(
        "DiscoverSliderType"
    )
    users = types(
        "UserSettingsNotificationsResponse", "interfaces/api/userSettingsInterfaces"
    )
    notifications = users.reference("UserSettingsNotificationsResponse")
    route = child(paths, "/user/{userId}/settings/notifications")
    bind(child(route, "get", "responses", "200"), notifications)
    bind(child(route, "post", "requestBody"), notifications)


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

    routes(api, source)
    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    info["description"] = (
        "Apinix uses Seerr's TypeScript and Zod definitions for selected operations. "
        "Look for `x-apinix-source` on generated models. "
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
