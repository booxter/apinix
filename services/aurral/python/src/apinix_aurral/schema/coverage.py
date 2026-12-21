"""Classify writes independently of the generated Aurral options."""

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_core.model import Collection, Section
from apinix_schema.coverage import managed_routes, operations
from apinix_schema.validation import check_coverage


def routes(method: str, paths: str) -> set[str]:
    return {f"{method} /{path}" for path in paths.split()}


SETUP = routes("POST", "onboarding/complete onboarding/hub-link auth/login auth/logout")

# Persistent settings with a separate lifecycle or no usable read/write pair.
UNMANAGED = (
    routes("PATCH", "connect plex")
    | routes(
        "PUT",
        """
        history-servers/{provider} hub-link/sharing library/monitoring/defaults
        logs/debug plugins/safe-mode hub-link/sign-in
    """,
    )
    | routes("POST", "news/feeds/disable")
)

PERSONAL = (
    routes(
        "PATCH",
        """
        inbox/{id} users/me/discover-layout users/me/listening-history
        users/me/lidarr-preferences lounge/{id}/settings
        """,
    )
    | routes(
        "PUT",
        """
        discover/spotify-import discover/trending/region hub-link/friends/{handle}
        hub-link/public-playlists/{playlistId} play-queue scrobbling/koito/link
        scrobbling/listenbrainz/link users/me/blend users/me/playlist-order
        users/me/theme wrapped/banner friend-libraries/share/{handle} lounge/{id}/state
    """,
    )
    | routes(
        "POST",
        """
        discover/blocked-tags discover/feedback discover/feedback/reset
        discover/feedback/restore discover/preferences discover/preferences/reset
        history-servers/{provider}/favorites inbox/read-all library/favorites
        library/favorites/restore play-events play-events/now-playing share-links
        share-links/import share-links/import/preview share-links/open
        share-links/plain star-prompt users/me/api-key/rotate users/me/password
        wrapped wrapped/playlist friend-libraries/copy friend-libraries/{grantId}/accept
        friend-libraries/{grantId}/sync lounge lounge/{id}/claim lounge/{id}/join
        lounge/{id}/leave lounge/{id}/queue lounge/{id}/queue/batch
    """,
    )
)

MEDIA = routes(
    "PUT",
    """
    library/albums/aurral/{canonicalId} library/albums/{id}
    library/canonical/artists/{id}/mbid library/tracks/aurral/{canonicalId}
    playlists/playlists/{playlistId}/retry-cycle playlists/shared-playlists/{playlistId}
    playlists/shared-playlists/{playlistId}/record-history
    playlists/shared-playlists/{playlistId}/track-availability
    artists/{mbid}/overrides library/albums/{albumId}
    library/albums/{albumId}/edition library/albums/{id}/release-group
    library/artists/{id}/mbid library/artists/{mbid} library/artwork/{kind}/{id}
    library/artwork/{kind}/{id}/url library/tracks/{id}/recording
    library/tracks/{trackId} playlists/artwork/{playlistId}
    playlists/flows/{flowId} playlists/flows/{flowId}/enabled
    playlists/static-playlists/{playlistId}
    playlists/static-playlists/{playlistId}/record-history
    playlists/static-playlists/{playlistId}/track-availability
    playlists/static-playlists/{playlistId}/track-order
    playlists/track-artwork/{jobId} playlists/track-artwork/{jobId}/url
""",
) | routes(
    "POST",
    """
    artists/release-groups/covers artists/release-groups/ratings
    discover/editorial/{playlistId}/library library/albums/aurral/{canonicalId}/cancel
    library/artists/{mbid}/refresh library/downloads/album
    library/downloads/album/search
    library/albums/{albumId}/refresh-tags library/albums/{albumId}/research
    library/artists/{mbid}/refresh-tags library/tracks/queue
    playlists/import/lastfm playlists/import/lastfm/preview
    playlists/import/listenbrainz playlists/import/listenbrainz/preview
    playlists/import/spotify playlists/import/spotify/preview
    playlists/import/youtube-music playlists/import/youtube-music/preview
    playlists/jobs/retry playlists/jobs/{jobId}/import-file
    playlists/jobs/{jobId}/link-file
    playlists/shared-playlists playlists/shared-playlists/{playlistId}/sync
    playlists/shared-playlists/{playlistId}/track-moves
    playlists/shared-playlists/{playlistId}/track-removals
    playlists/shared-playlists/{playlistId}/tracks
    playlists/shared-playlists/{playlistId}/tracks/{jobId}/research
    artists/{mbid}/appears-on discover/playlists/{provider}/{playlistId}/library
    library/albums library/albums/lookup/batch library/albums/request
    library/albums/{albumId}/cancel library/artists
    library/artists/{mbid}/monitoring/preview library/downloads/track
    library/downloads/tracks/{trackId}/replacement-job
    library/downloads/tracks/{trackId}/research library/files/cleanup
    library/files/ingest library/files/ingest/check library/files/operations/{id}/cancel
    library/files/operations/{id}/dismiss library/files/operations/{id}/remove-sources
    library/lookup/batch library/radio playlists/artwork/{playlistId}/generate
    playlists/artwork/{playlistId}/restore playlists/artwork/{playlistId}/shuffle
    playlists/flows playlists/flows/{flowId}/download
    playlists/flows/{flowId}/static-playlist
    playlists/flows/{flowId}/tracks/{jobId}/research playlists/import
    playlists/import/preview playlists/import/spotify/oauth/complete
    playlists/import/spotify/oauth/start playlists/jobs/cancel
    playlists/jobs/{jobId}/approve playlists/jobs/{jobId}/cancel
    playlists/jobs/{jobId}/deny playlists/jobs/{jobId}/manual-search
    playlists/jobs/{jobId}/manual-search/select playlists/jobs/{jobId}/retry
    playlists/playlist/{playlistType}/create playlists/quality-upgrades
    playlists/quality-upgrades/{playlistId}/{jobId} playlists/research-missing
    playlists/reset playlists/start/{flowId} playlists/static-playlists
    playlists/static-playlists/{playlistId}/members
    playlists/static-playlists/{playlistId}/sync
    playlists/static-playlists/{playlistId}/track-moves
    playlists/static-playlists/{playlistId}/track-removals
    playlists/static-playlists/{playlistId}/tracks
    playlists/static-playlists/{playlistId}/tracks/{jobId}/research
""",
)

ACTIONS = routes(
    "POST",
    """
    auth/hub/desktop/complete auth/hub/desktop/start auth/hub/direct/complete
    auth/hub/direct/start auth/hub/exchange auth/plex/login/complete auth/plex/login/pin
    plugins/catalog/install settings/gotify/test settings/lidarr/apply-community-guide
    settings/navidrome/test settings/playback/{key}/test settings/plex/auth/check
    settings/plex/auth/pin settings/plex/resources settings/plex/sync settings/plex/test
    settings/slskd/managed/dismiss-prompt settings/slskd/managed/rescan
    settings/slskd/managed/setup settings/slskd/managed/switch-manual
    settings/slskd/managed/uninstall settings/slskd/managed/update
    users/me/plex-link/oauth/complete users/me/plex-link/oauth/pin
    users/{id}/plex-link/managed webhooks/lidarr
    auth/api-key/rotate auth/connect-exchange auth/google/exchange
    auth/google/link/start auth/oidc/exchange auth/oidc/link/start auth/pair
    auth/pairing-codes auth/reauth backup/restore connect/disable connect/enable
    connect/reconnect discover/clear discover/clear-discovery discover/refresh
    filesystem/ensure health/stream-token history-servers/{provider}/sync
    hub-link image-proxy inbox/refresh library/lidarr-conversion/dismiss
    library/lidarr-conversion/plugin library/monitoring/defaults/preview
    library/refresh logs/client logs/fresh mcp playlists/worker/start
    playlists/worker/stop plex/sign-in plex/sign-in/{id} plugins/dev-keys
    plugins/install plugins/install/inspect plugins/updates
    plugins/{id}/actions/{action} plugins/{id}/test plugins/{id}/update
    settings/download-clients/{key}/test settings/nzbget/test
    settings/prowlarr/test settings/sabnzbd/test settings/slskd/test
    settings/storage-health/check settings/tasks/clear-stale
    settings/webhook/test settings/ytdlp/test
""",
)


REVIEWED = SETUP | UNMANAGED | PERSONAL | MEDIA | ACTIONS


def check_routes(
    api: OpenAPI, sections: dict[str, Section], resources: dict[str, Collection]
) -> None:
    # Reads and deletes are documented. Neither can introduce a managed write.
    managed = managed_routes(sections, resources)
    remaining = {
        route
        for route in operations(api) - managed
        if not route.startswith(("GET ", "DELETE "))
    }
    check_coverage("Aurral operations", remaining, REVIEWED)
    if overlap := REVIEWED & managed:
        raise ValueError(f"Duplicate Aurral operations: {sorted(overlap)}")
