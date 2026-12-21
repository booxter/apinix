"""Require review of each write registered by Audiobookshelf."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section
from apinix_schema.coverage import managed_routes, operations
from apinix_schema.validation import check_coverage


def routes(method: str, paths: str) -> set[str]:
    return {f"{method} /api/{path}" for path in paths.split()}


SETUP = {"POST /init", "POST /login", "POST /logout"}

# Per-user device registration and library ordering have separate lifecycles.
PERSONAL = routes(
    "POST", "me/item/{id}/bookmark me/ereader-devices emails/ereader-devices"
) | routes(
    "PATCH",
    """
    me/item/{id}/bookmark me/password me/progress/batch/update
    me/progress/{libraryItemId} me/progress/{libraryItemId}/{episodeId}
    users/{id}/openid-unlink
    """,
)

ACTIONS = routes(
    "POST",
    """
    libraries/order libraries/{id}/scan libraries/{id}/remove-metadata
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
    authors/{id} collections/{id} items/{id}/cover items/{id}/ebook/{fileid}/status
    items/{id}/media items/{id}/tracks libraries/{id}/narrators/{narratorId}
    playlists/{id} podcasts/{id}/episode/{episodeId} series/{id}
    """,
) | routes(
    "POST",
    """
    authors/{id}/image authors/{id}/match collections collections/{id}/batch/add
    collections/{id}/batch/remove collections/{id}/book
    feeds/collection/{collectionId}/open
    feeds/item/{itemId}/open feeds/series/{seriesId}/open feeds/{id}/close genres/rename
    items/batch/delete items/batch/get items/batch/quickmatch items/batch/scan
    items/batch/update items/{id}/chapters items/{id}/cover items/{id}/match
    items/{id}/play items/{id}/play/{episodeId} items/{id}/scan playlists
    playlists/collection/{collectionId} playlists/{id}/batch/add
    playlists/{id}/batch/remove playlists/{id}/item podcasts podcasts/feed
    podcasts/opml/create podcasts/opml/parse podcasts/{id}/download-episodes
    podcasts/{id}/match-episodes podcasts/episodes/batch/delete
    podcasts/episodes/batch/download podcasts/episodes/batch/get
    podcasts/episodes/batch/update share/mediaitem tags/rename
    """,
)

REVIEWED = SETUP | PERSONAL | ACTIONS | MEDIA

PENDING = routes(
    "PATCH",
    "api-keys/{id} auth-settings backups/path notifications/{id} "
    "sorting-prefixes users/{id}",
) | routes("POST", "api-keys custom-metadata-providers notifications users")


def check_routes(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    writes = {key for key in operations(api) if not key.startswith(("GET ", "DELETE "))}
    check_coverage(
        "Audiobookshelf writes",
        writes,
        managed_routes(sections, resources),
        REVIEWED,
        PENDING,
    )
