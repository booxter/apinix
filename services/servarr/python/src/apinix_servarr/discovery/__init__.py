from collections.abc import Iterator
from pathlib import Path

from apinix_discovery.server import Server
from apinix_servarr.shared import is_secret

from .server import serve
from .swagger import documents


def public_template(value: object) -> object:
    """Omit private defaults, including fields in nested presets."""
    if isinstance(value, list):
        return [public_template(item) for item in value]
    if not isinstance(value, dict):
        return value
    private = is_secret(value.get("type"), value.get("privacy", "normal"))
    return {
        key: public_template(item)
        for key, item in value.items()
        if key != "value" or not private
    }


def templates(
    server: Server, document: dict[str, object], version: int
) -> dict[str, object]:
    paths = document["paths"]
    if not isinstance(paths, dict):
        raise TypeError("Expected OpenAPI paths")
    return {
        path: public_template(server.get(path))
        for path, route in paths.items()
        if path.startswith(f"/api/v{version}/")
        and path.endswith("/schema")
        and "get" in route
    }


def capture(
    server: Server, document: dict[str, object], version: int
) -> Iterator[tuple[str, object]]:
    yield f"v{version}/openapi.json", document
    captured = templates(server, document, version)
    yield f"v{version}/templates.json", captured

    profile = captured.get(f"/api/v{version}/qualityprofile/schema")
    if isinstance(profile, dict) and "language" in profile:
        yield f"v{version}/languages.json", server.get(f"/api/v{version}/language")


def discover(executable: Path, assembly: Path) -> Iterator[tuple[str, object]]:
    apis = list(documents(assembly))
    with serve(executable) as server:
        for version, document in apis:
            yield from capture(server, document, version)
