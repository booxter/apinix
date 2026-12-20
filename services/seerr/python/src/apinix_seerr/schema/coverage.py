from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section
from apinix_schema.validation import check_coverage

# Commands, diagnostics and discovery do not describe desired state.
ACTIONS = {
    "POST main/regenerate",
    "POST initialize",
    "POST metadatas/test",
    "POST jobs/{jobId}/run",
    "POST jobs/{jobId}/cancel",
    "POST cache/{cacheId}/flush",
    "POST cache/dns/{dnsEntry}/flush",
    "POST radarr/test",
    "POST sonarr/test",
    *(
        f"POST {server}/{action}"
        for server in ("jellyfin", "plex")
        for action in ("library/sync", "sync")
    ),
}
UNMANAGED = {
    "DELETE radarr/{radarrId}",
    "DELETE sonarr/{sonarrId}",
    "POST discover",
    "POST discover/add",
    "PUT discover/{sliderId}",
    "DELETE discover/{sliderId}",
}


def check_routes(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    candidates = {
        f"{method.upper()} {path.removeprefix('/settings/')}"
        for path, route in api.paths.items()
        if path.startswith("/settings/")
        for method in ("post", "put", "patch", "delete")
        if getattr(route, method)
    }
    writes = [section["write"] for section in sections.values()]
    writes.extend(resource["write"] for resource in resources.values())
    writes.extend(
        resource["insert"] for resource in resources.values() if "insert" in resource
    )
    managed = {
        f"{write['method']} {write['path'].removeprefix('/settings/')}"
        for write in writes
    }
    tests = {f"{key}/test" for key in managed if key.startswith("POST notifications/")}
    check_coverage(
        "Seerr settings operations", candidates, managed, tests, ACTIONS, UNMANAGED
    )
