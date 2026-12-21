# Upstream follow-up

- **Routes** — Keep `docs/root.yaml` in sync with `ApiRouter.js`. The author
  image update uses POST. Publish initialization, login and API key schemas.
- **Server** — Publish request models for settings, sorting prefixes and
  authentication, separate from the stored record. Include the server
  settings returned by authorization. Redact credentials in auth debug logs.
- **Libraries** — Document book and podcast options separately and distinguish
  folder creation by path from replacement by ID. Omitting IDs can remove items.
- **Credentials** — Mark the SMTP password, OIDC client secret, user password
  and metadata provider header with `format: password`.
- **Devices** — Reject empty specific-user grants instead of widening access.
- **Notifications** — Use the ID in the URL on update and document which
  global fields must be sent together.
- **Users** — Publish the account and permission request and response models.
