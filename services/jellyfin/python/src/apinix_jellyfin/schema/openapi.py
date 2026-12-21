"""Resolve the configuration factory registrations for this server."""

import json
from copy import deepcopy
from pathlib import Path

from apinix_schema.components import Schema, mapping
from apinix_schema.enrich import child, credential

ROOT = "/System/Configuration"


def named_routes(paths: Schema, stores: dict[str, str]) -> None:
    template = child(paths, ROOT + "/{key}")
    for key, component in stores.items():
        if key == "branding":
            # Its dedicated update model excludes the splash screen path.
            continue
        path = f"{ROOT}/{key}"
        if path in paths:
            raise ValueError(f"Conflicting configuration route: {path}")
        route = deepcopy(template)
        route["x-apinix-source"] = "stores.json"
        for method in ("get", "post"):
            operation = child(route, method)
            operation.pop("parameters")
            operation.pop("operationId")
            operation["summary"] = f"{method.upper()} {key} configuration"
        ref = {"$ref": f"#/components/schemas/{component}"}
        response = child(
            route, "get", "responses", "200", "content", "application/json"
        )
        response["schema"] = ref
        for media in child(route, "post", "requestBody", "content").values():
            mapping(media)["schema"] = ref
        paths[path] = route


def discover(source: Path) -> Schema:
    api = mapping(json.loads((source / "openapi.json").read_bytes()))
    named_routes(child(api, "paths"), json.loads((source / "stores.json").read_bytes()))
    for component, field in (
        ("CustomDatabaseOptions", "ConnectionString"),
        ("NetworkConfiguration", "CertificatePassword"),
        ("ListingsProviderInfo", "Password"),
        ("StartupUserDto", "Password"),
        ("CreateUserByName", "Password"),
        ("AuthenticateUserByName", "Pw"),
        ("UpdateUserPassword", "CurrentPassword"),
        ("UpdateUserPassword", "CurrentPw"),
        ("UpdateUserPassword", "NewPw"),
    ):
        credential(child(api, "components", "schemas", component), field)
    info = child(api, "info")
    info["title"] = f"{info['title']} (discovered)"
    return api
