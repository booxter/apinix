## Name files containing several episodes

Enable `settings.naming.renameEpisodes` and use season and episode numbers
in the filename format. Set `settings.naming.multiEpisodeStyle = "PrefixedRange";`
for a range like `S01E01-E03` or choose `"Repeat"` for `S01E01E02E03`.

## Upgrade to 1080p

Allow 720p and 1080p web releases. Stop upgrading at **WEB 1080p**.
For an existing profile, match its group names. Unlisted groups stay unchanged.

```nix
--8<-- "examples/servarr/tv-quality.nix"
```

## Skip the wait for priority shows

Wait 15 minutes for torrents by default. Assign the `priority` tag to
shows that should download immediately.

```nix
--8<-- "examples/servarr/delay.nix"
```

## Filter an existing import list

Replace `Archive` with your Sonarr import list name. Use tag labels
from the **source** server. This also sets the language for imported shows.

```nix
--8<-- "examples/servarr/tv-import.nix"
```
