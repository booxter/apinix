"""Review every Seerr operation, including commands exposed through GET."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section
from apinix_schema.validation import check_coverage


def reads(paths: str) -> set[str]:
    return {f"GET /{path}" for path in paths.split()}


SUPPORT = reads("""
    status status/appdata auth/me regions languages genres/movie genres/tv
    service/radarr service/radarr/{radarrId} service/sonarr service/sonarr/{sonarrId}
    service/sonarr/lookup/{tmdbId} settings/about settings/cache settings/logs
    settings/plex/devices/servers settings/plex/users settings/jellyfin/users
    settings/plex/sync settings/jellyfin/sync settings/notifications/pushover/sounds
    settings/radarr/{radarrId}/profiles user/{userId} user/{userId}/quota
    user/jellyfin/{jellyfinUserId} blocklist/{tmdbId}
""")

SETUP = {"GET /settings/public", "POST /auth/jellyfin", "POST /settings/initialize"}

ACTIONS = {
    "POST /settings/main/regenerate",
    "POST /settings/metadatas/test",
    "POST /settings/jobs/{jobId}/run",
    "POST /settings/jobs/{jobId}/cancel",
    "POST /settings/cache/{cacheId}/flush",
    "POST /settings/cache/dns/{dnsEntry}/flush",
    "POST /settings/radarr/test",
    "POST /settings/sonarr/test",
    "GET /settings/discover/reset",
    "POST /overrideRule/advancedRequest",
    "POST /blocklist/collection/{collectionId}",
    "DELETE /blocklist/collection/{collectionId}",
    "POST /user/import-from-plex",
    "POST /user/import-from-jellyfin",
    *(
        f"POST /settings/{server}/{action}"
        for server in ("jellyfin", "plex")
        for action in ("library/sync", "sync")
    ),
}

# Deletion, account linking and alternate write routes are deliberately unmanaged.
UNMANAGED = {
    "DELETE /settings/radarr/{radarrId}",
    "DELETE /settings/sonarr/{sonarrId}",
    "GET /settings/discover",
    "POST /settings/discover",
    "POST /settings/discover/add",
    "PUT /settings/discover/{sliderId}",
    "DELETE /settings/discover/{sliderId}",
    "GET /overrideRule",
    "POST /overrideRule",
    "PUT /overrideRule/{ruleId}",
    "DELETE /overrideRule/{ruleId}",
    "GET /blocklist",
    "POST /blocklist",
    "DELETE /blocklist/{tmdbId}",
    "PUT /user",
    "PUT /user/{userId}",
    "DELETE /user/{userId}",
    "GET /user/{userId}/settings/password",
    "POST /user/{userId}/settings/password",
    "GET /user/{userId}/settings/permissions",
    *(
        f"{method} /user/{{userId}}/settings/linked-accounts/{server}"
        for method in ("POST", "DELETE")
        for server in ("plex", "jellyfin")
    ),
    "POST /user/{userId}/settings/linked-accounts/jellyfin/quickconnect",
}

OUTSIDE = reads("""
    auth/jellyfin/quickconnect/check user/{userId}/pushSubscriptions
    user/{userId}/pushSubscription/{endpoint} user/{userId}/requests
    user/{userId}/watchlist
    user/{userId}/watch_data blacklist blacklist/{tmdbId}
    search search/keyword search/company discover/movies discover/movies/genre/{genreId}
    discover/movies/language/{language} discover/movies/studio/{studioId}
    discover/movies/upcoming
    discover/tv discover/tv/language/{language} discover/tv/genre/{genreId}
    discover/tv/network/{networkId} discover/tv/upcoming discover/trending
    discover/keyword/{keywordId}/movies discover/genreslider/movie
    discover/genreslider/tv
    discover/watchlist request request/count request/{requestId}
    movie/{movieId} movie/{movieId}/recommendations movie/{movieId}/similar
    movie/{movieId}/ratings movie/{movieId}/ratingscombined tv/{tvId}
    tv/{tvId}/season/{seasonNumber}
    tv/{tvId}/recommendations tv/{tvId}/similar tv/{tvId}/ratings person/{personId}
    person/{personId}/combined_credits media media/{mediaId}/watch_data
    collection/{collectionId}
    studio/{studioId} network/{networkId} backdrops issue issue/count issue/{issueId}
    issueComment/{commentId} keyword/{keywordId} watchproviders/regions
    watchproviders/movies
    watchproviders/tv certifications/movie certifications/tv
""") | {
    "POST /auth/plex",
    "POST /auth/jellyfin/quickconnect/initiate",
    "POST /auth/jellyfin/quickconnect/authenticate",
    "POST /auth/local",
    "POST /auth/logout",
    "POST /auth/reset-password",
    "POST /auth/reset-password/{guid}",
    "POST /user/registerPushSubscription",
    "DELETE /user/{userId}/pushSubscription/{endpoint}",
    "POST /blacklist",
    "DELETE /blacklist/{tmdbId}",
    "POST /watchlist",
    "DELETE /watchlist/{tmdbId}",
    "POST /request",
    "DELETE /request/{requestId}",
    "PUT /request/{requestId}",
    "POST /request/{requestId}/retry",
    "POST /request/{requestId}/{status}",
    "DELETE /media/{mediaId}",
    "DELETE /media/{mediaId}/file",
    "POST /media/{mediaId}/{status}",
    "POST /issue",
    "DELETE /issue/{issueId}",
    "POST /issue/{issueId}/comment",
    "DELETE /issueComment/{commentId}",
    "PUT /issueComment/{commentId}",
    "POST /issue/{issueId}/{status}",
}


def managed_routes(
    sections: dict[str, Section], resources: dict[str, Collection]
) -> set[str]:
    managed = {
        f"GET {item['path']}" for item in [*sections.values(), *resources.values()]
    }
    writes = [section["write"] for section in sections.values()]
    for resource in resources.values():
        if "write" in resource:
            writes.append(resource["write"])
        if "insert" in resource:
            writes.append(resource["insert"])
        writes.extend(resource.get("parts", {}).values())
        for key in resource.get("readParts", []):
            managed.add(f"GET {resource['parts'][key]['path']}")
    managed.update(f"{write['method']} {write['path']}" for write in writes)
    return managed


def check_routes(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    candidates = {
        f"{method.upper()} {path}"
        for path, route in api.paths.items()
        for method in (
            "get",
            "post",
            "put",
            "patch",
            "delete",
            "head",
            "options",
            "trace",
        )
        if getattr(route, method)
    }
    managed = managed_routes(sections, resources)
    tests = {
        f"{key}/test"
        for key in managed
        if key.startswith("POST /settings/notifications/")
    }
    reviewed = SUPPORT | SETUP | ACTIONS | UNMANAGED | OUTSIDE | tests
    check_coverage("Seerr operations", candidates, managed, reviewed)
    if stale := reviewed - (candidates - managed):
        raise ValueError(f"Stale Seerr classifications: {sorted(stale)}")
