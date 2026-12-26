"""Account for all mounted operations, including commands disguised as GETs."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section
from apinix_schema.coverage import managed_routes, operations
from apinix_schema.fields import properties
from apinix_schema.openapi import RequestFields
from apinix_schema.validation import check_coverage, wire_fields


def routes(method: str, paths: str) -> set[str]:
    return {f"{method} /api/{path}" for path in paths.split()}


SETUP = {"POST /init", "POST /login", "GET /status"}

# Authentication exchanges and liveness probes have no desired state.
SESSION = {
    "POST /logout",
    "POST /auth/refresh",
    "GET /auth/openid",
    "GET /auth/openid/mobile-redirect",
    "GET /auth/openid/callback",
    "GET /auth/openid/config",
    "GET /ping",
    "GET /healthcheck",
}

STREAMING = {
    "GET /public/share/{slug}",
    "GET /public/share/{slug}/track/{index}",
    "GET /public/share/{slug}/cover",
    "GET /public/share/{slug}/download",
    "PATCH /public/share/{slug}/progress",
    "GET /public/session/{id}/track/{index}",
    "GET /hls/{stream}/{file}",
    "GET /feed/{slug}",
    "GET /feed/{slug}/cover*",
    "GET /feed/{slug}/item/{episodeId}/*",
}

# Alternative writes for libraries.displayOrder and email.ereaderDevices.
EQUIVALENT = routes("POST", "libraries/order me/ereader-devices emails/ereader-devices")

# Playback state and interactive account actions.
PERSONAL = routes("POST", "me/item/{id}/bookmark") | routes(
    "PATCH",
    """
    me/item/{id}/bookmark me/password me/progress/batch/update
    me/progress/{libraryItemId} me/progress/{libraryItemId}/{episodeId}
    """,
)

ACTIONS = routes(
    "POST",
    """
    libraries/{id}/scan libraries/{id}/remove-metadata
    backups backups/upload cache/items/purge cache/purge emails/send-ebook-to-device
    emails/test filesystem/pathexists upload validate-cron watcher/update
    session/local session/local-all session/{id}/close session/{id}/sync
    sessions/batch/delete tools/batch/embed-metadata tools/item/{id}/embed-metadata
    tools/item/{id}/encode-m4b
    """,
)

MEDIA = routes(
    "PATCH",
    """
    authors/{id} items/{id}/cover items/{id}/ebook/{fileid}/status
    items/{id}/tracks libraries/{id}/narrators/{narratorId}
    podcasts/{id}/episode/{episodeId} series/{id}
    """,
) | routes(
    "POST",
    """
    authors/{id}/image authors/{id}/match
    genres/rename
    items/batch/delete items/batch/get items/batch/quickmatch items/batch/scan
    items/batch/update items/{id}/chapters items/{id}/cover items/{id}/match
    items/{id}/play items/{id}/play/{episodeId} items/{id}/scan podcasts/feed
    podcasts/opml/create podcasts/opml/parse podcasts/{id}/download-episodes
    podcasts/{id}/match-episodes podcasts/episodes/batch/delete
    podcasts/episodes/batch/download podcasts/episodes/batch/get
    podcasts/episodes/batch/update tags/rename
    """,
)

COMMANDS = routes(
    "GET",
    """
    backups/{id}/apply libraries/{id}/matchall notifications/test
    notifications/{id}/test podcasts/{id}/checknew podcasts/{id}/clear-queue
    me/progress/{id}/remove-from-continue-listening
    me/series/{id}/remove-from-continue-listening
    me/series/{id}/readd-to-continue-listening
""",
)

# Content editing, historical records and transient jobs.
CONTENT = routes(
    "DELETE",
    """
    libraries/{id}/issues libraries/{id}/narrators/{narratorId}
    items/{id}/cover items/{id}/file/{fileid} me/sessions/{id}
    me/progress/{id} me/item/{id}/bookmark/{time} backups/{id}
    authors/{id} authors/{id}/image sessions/{id} podcasts/{id}/episode/{episodeId}
    tools/item/{id}/encode-m4b tags/{tag} genres/{genre}
""",
)

READS = routes(
    "GET",
    """
    libraries/{id}/episode-downloads
    libraries/{id}/series libraries/{id}/series/{seriesId}
    libraries/{id}/collections libraries/{id}/playlists libraries/{id}/personalized
    libraries/{id}/filterdata libraries/{id}/search libraries/{id}/stats
    libraries/{id}/authors libraries/{id}/narrators libraries/{id}/recent-episodes
    libraries/{id}/opml libraries/{id}/podcast-titles libraries/{id}/download
    items/{id}/download items/{id}/cover items/{id}/metadata-object
    items/{id}/ffprobe/{fileid} items/{id}/file/{fileid}
    items/{id}/file/{fileid}/download items/{id}/ebook items/{id}/ebook/{fileid}
    users/online users/{id} users/{id}/listening-sessions users/{id}/listening-stats
    collections/{id} playlists/{id} me me/sessions me/progress me/bookmarks
    me/bookmarks/{libraryItemId} me/listening-sessions
    me/item/listening-sessions/{libraryItemId}
    me/item/listening-sessions/{libraryItemId}/{episodeId} me/listening-stats
    me/progress/{id} me/progress/{id}/{episodeId}
    me/items-in-progress me/stats/year/{year}
    backups/{id}/download filesystem authors/{id} authors/{id}/image series/{id}
    sessions sessions/open session/{id}
    podcasts/{id}/downloads podcasts/{id}/search-episode
    podcasts/{id}/episode/{episodeId} notificationdata search/covers search/books
    search/podcast search/authors search/chapters search/providers stats/year/{year}
    stats/server tasks tags genres logger-data
""",
)

# Per-member operations and playlist imports are covered by ordered membership.
MEMBERSHIP = routes(
    "DELETE",
    """
    collections/{id}/book/{bookId}
    playlists/{id}/item/{libraryItemId} playlists/{id}/item/{libraryItemId}/{episodeId}
""",
) | routes(
    "POST",
    "collections/{id}/book playlists/{id}/item playlists/collection/{collectionId}",
)

HANDLED_ROUTES = {
    "GET /api/libraries/{id}",
    "POST /api/share/mediaitem",
    "POST /api/collections/{id}/batch/add",
    "POST /api/collections/{id}/batch/remove",
    "POST /api/playlists/{id}/batch/add",
    "POST /api/playlists/{id}/batch/remove",
    "PATCH /api/users/{id}/openid-unlink",
    "GET /api/libraries/{id}/items",
    "POST /api/feeds/collection/{collectionId}/open",
    "POST /api/feeds/item/{itemId}/open",
    "POST /api/feeds/series/{seriesId}/open",
}

REVIEWED = (
    SETUP
    | SESSION
    | STREAMING
    | EQUIVALENT
    | PERSONAL
    | ACTIONS
    | MEDIA
    | READS
    | COMMANDS
    | CONTENT
    | MEMBERSHIP
    | HANDLED_ROUTES
)


def check_routes(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    available = operations(api)
    check_coverage("missing handler routes", HANDLED_ROUTES | SETUP, available)
    check_coverage(
        "Audiobookshelf operations",
        available,
        managed_routes(sections, resources),
        REVIEWED,
    )
    fields = RequestFields(api)
    check_coverage(
        "share inputs",
        set(
            fields.request_model(
                {"path": "/api/share/mediaitem", "method": "POST"}
            ).properties
            or {}
        ),
        wire_fields(resources["shares"]),
        {"mediaItemType", "mediaItemId"},
    )
    for kind in ("item", "collection", "series"):
        feed = fields.posted(f"/api/feeds/{kind}/{{{kind}Id}}/open")
        check_coverage(
            "feed inputs",
            set(properties(feed)),
            wire_fields(resources["feeds"]),
            {"slug"},
        )
    for name, section in sections.items():
        write = section["write"]
        managed = wire_fields(section) | set(write.get("project", {}))
        # The stored email record includes its server-assigned identifier.
        ignored = {"id"} if name == "email" else set()
        check_coverage(
            name, set(fields.request_model(write).properties or {}), managed, ignored
        )
    for name, resource in resources.items():
        managed = wire_fields(resource)
        identity = resource["identity"]
        if isinstance(identity, str):
            managed.add(identity)
        # Account activity belongs to the signed-in client.
        ignored = {"lastSeen"} if name == "users" else set()
        if name == "playlists":
            # PlaylistController explicitly rejects attempts to change the owner.
            ignored.add("userId")
        for operation in (resource.get("write"), resource.get("insert")):
            if operation and "body" not in operation:
                check_coverage(
                    name,
                    set(fields.request_model(operation).properties or {}),
                    managed,
                    ignored,
                )
