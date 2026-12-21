# Upstream follow-up

- **Routes** — Keep `docs/root.yaml` in sync with `ApiRouter.js`. The author
  image update uses POST. Publish initialization, login and API key schemas.
- **Server** — Publish request models for settings, sorting prefixes and
  authentication, separate from the stored record. Include the server
  settings returned by authorization. Redact credentials in auth debug logs.
- **Libraries** — Document book and podcast options separately and distinguish
  folder creation by path from replacement by ID. Omitting IDs can remove items.
  Document both path spellings and reserve displayOrder for updates.
- **Credentials** — Mark the SMTP password, OIDC client secret, user password
  and metadata provider header with `format: password`.
- **Devices** — Reject empty specific-user grants instead of widening access.
- **Notifications** — Use the ID in the URL on update and document which
  global fields must be sent together.
- **Users** — Publish the account and permission request and response models.
- **Podcasts** — Document the creation envelope, the two media update types
  and the retention fields accepted only after creation.
- **RSS** — Include feed metadata options and the three open routes.
- **Collections and playlists** — Publish the membership and ordering
  operations. The playlist PATCH rejects changes to the library and user.
  Report invalid books instead of silently accepting partial batch additions.
- **Sharing** — Document the required expiration in milliseconds and the
  conversion from zero to null. Expose authenticated episode share readback.
  Opening a public share to inspect it creates a playback session.
- **Replacement** — Allow updates to providers, feeds and shares without
  reissuing their IDs. Deleting a provider resets the libraries using it.
