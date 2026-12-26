## Select indexer categories

Set `resources.indexer.Archive.fields.categories = [ "Lossless" ];` for
an existing Newznab or Torznab indexer named `Archive`. Use the exact
names shown by Lidarr. Unknown or duplicate names stop planning.
Lidarr can return cached or default categories when the indexer is offline.

## Replace colons in filenames

Enable `settings.naming.replaceIllegalCharacters` and set
`settings.naming.colonReplacementFormat = "Smart";` to turn `Artist: Title`
into `Artist - Title` and `12:30` into `12-30`.

## Connect qBittorrent

Use the local qBittorrent Web UI on port 8080. The `music` category
keeps Lidarr downloads separate from other torrents.

```nix
--8<-- "examples/servarr/music-client.nix"
```

## Upgrade albums to lossless audio

Allow high-quality lossy releases now and upgrade to lossless when available.
The cutoff tells Lidarr when to stop upgrading. Other quality groups
keep their current settings.

```nix
--8<-- "examples/servarr/music-quality.nix"
```

## Set defaults for a music folder

Create `/srv/music` and give Lidarr write access. This uses the **Music**
profile above. Replace **Standard** with your metadata profile name.

```nix
--8<-- "examples/servarr/music-folder.nix"
```

## Give Usenet a head start

For artists tagged `prefer-usenet`, allow Usenet downloads immediately
and wait 30 minutes for torrents.

```nix
--8<-- "examples/servarr/music-delay.nix"
```

## Filter an existing import list

Replace `Archive` with the name of your Lidarr import list. Use the
profile name and tag label from the **source** Lidarr server.

```nix
--8<-- "examples/servarr/music-import.nix"
```
