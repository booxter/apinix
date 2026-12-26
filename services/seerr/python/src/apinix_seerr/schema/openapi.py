"""Bind API operations to the settings models returned by Seerr's handlers."""

import json
from collections.abc import Mapping
from pathlib import Path

from apinix_schema.components import Components, Schema, mapping
from apinix_schema.enrich import child, request

from .inputs import inputs as enrich_inputs


def bind(body: Schema, model: Mapping[str, object]) -> None:
    media = child(body, "content", "application/json")
    if "schema" not in media:
        raise ValueError("Missing upstream JSON schema")
    media["schema"] = model


def capture(source: Path, name: str) -> Schema:
    return mapping(json.loads((source / "models" / f"{name}.json").read_bytes()))


def choices(source: Path, name: str) -> Schema:
    ids = capture(source, name)
    return {"enum": list(ids.values()), "x-apinix-named-ids": ids}


def flags(source: Path, name: str, file: str) -> Schema:
    return {
        "x-apinix-named-flags": capture(source, name),
        "x-apinix-source": {
            "kind": "typescript",
            "entryPoint": f"server/{file}.ts",
            "symbol": name,
        },
    }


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

    schemas["DiscoveredDiscoverSliderType"] = {
        "type": "number",
        **choices(source, "DiscoverSliderType"),
        "x-apinix-source": {
            "kind": "typescript",
            "entryPoint": "server/constants/discover.ts",
            "symbol": "DiscoverSliderType",
        },
    }
    child(schemas, "DiscoverSlider", "properties", "isBuiltIn")["readOnly"] = True
    child(schemas, "DiscoverSlider", "properties")["type"] = {
        "$ref": "#/components/schemas/DiscoveredDiscoverSliderType"
    }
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
    schemas = child(api, "components", "schemas")
    permissions = flags(source, "Permission", "lib/permissions")
    main = child(schemas, "DiscoveredMainSettings", "properties")
    child(main, "defaultPermissions").update(permissions)
    user = request(paths, "/user/{userId}/settings/permissions")
    child(user, "properties", "permissions").update(permissions)

    ntfy = child(schemas, "DiscoveredNotificationAgentNtfy", "properties", "options")
    priority = child(ntfy, "properties", "priority")
    priority.update(choices(source, "NtfyPriority"))
    priority["x-apinix-source"] = (
        "src/components/Settings/Notifications/NotificationsNtfy/index.tsx"
    )
    events = flags(source, "Notification", "lib/notifications/index")
    enrich_inputs(paths, schemas, events)
    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    info["description"] = (
        "Apinix uses Seerr's TypeScript and Zod definitions for selected operations. "
        "Look for `x-apinix-source` on generated models. "
        "A field in a response may not be writable. Other operations retain Seerr's "
        "published definitions.\n\n" + str(info.get("description", ""))
    )
    return api
