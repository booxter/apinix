## Select indexer categories

Set `resources.indexer.Archive.fields.categories = [ "Movies" ];` for
an existing Newznab or Torznab indexer named `Archive`. Use the exact
names shown by Radarr. Unknown or duplicate names stop planning.
Radarr can return cached or default categories when the indexer is offline.

## Map a download folder

If the client reports `/downloads/` but Radarr sees the same files at
`/srv/downloads/`, map the two paths. Use the host from the download
client settings.

```nix
--8<-- "examples/servarr/remote-path.nix"
```

## Prefer Ukrainian audio

Give releases with Ukrainian audio 42 extra points in the **Any** profile.
Keep the movie's original language as the default.

```nix
--8<-- "examples/servarr/format.nix"
```

## Tag movies by profile

Apply the `general` tag to movies that use **Any**.

```nix
--8<-- "examples/servarr/auto-tag.nix"
```

## Filter an existing import list

Replace `Archive` with your Radarr import list name. Use the exact profile
name and tag label from the **source** Radarr server.

```nix
--8<-- "examples/servarr/movie-import.nix"
```

## Send a webhook when Radarr grabs a release

Point the URL at your local webhook receiver.

```nix
--8<-- "examples/servarr/webhook.nix"
```
