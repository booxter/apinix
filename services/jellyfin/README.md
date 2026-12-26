# Maintaining Jellyfin integrations

- Jellyfin's named configuration route omits the store-to-model mapping.
  Read it from the packaged factories. Ask upstream for request schemas
  per store and `format: password` on the credential properties in
  [the enrichment step](python/src/apinix_jellyfin/schema/openapi.py).
  Keep those properties file-only until the annotations are available.
- A Jellyfin plugin can have several installed versions. Check the states
  used by the Jellyfin runtime against the published enum. Installation and
  activation can require a restart between commands.
