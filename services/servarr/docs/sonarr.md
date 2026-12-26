## Select indexer categories

Use the exact names shown for a Newznab or Torznab indexer. You can
also set `fields.animeCategories` for anime searches.

```nix
services.sonarr.apinix.resources.indexer.Archive = {
  implementation = "Newznab";
  fields.baseUrl = "https://news.example.org";
  secretFiles.apiKey = "/run/secrets/news-api-key";
  fields.categories = [ "TV" ];
};
```

Preview and apply ask Sonarr for that indexer's choices. Sonarr can
return cached or default categories when the indexer is offline. Unknown
or duplicate names stop planning.

## Replace colons in filenames

Enable `settings.naming.replaceIllegalCharacters` and set
`settings.naming.colonReplacementFormat = "Smart";` to turn `Show: Title`
into `Show - Title` and `12:30` into `12-30`. Choose `"Custom"`
to supply your own text in `settings.naming.customColonReplacementFormat`.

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

## Tag shows that leave your import lists

Keep the shows in your library and mark them with the `archived` tag.
Sonarr assigns the tag when a show disappears from your lists.

```nix
services.sonarr.apinix = {
  resources.tag.archived = { };
  settings.importlist = {
    listSyncLevel = "keepAndTag";
    listSyncTag = "archived";
  };
};
```

If the tag already exists, you can omit `resources.tag.archived`.
To clear the selection, set `listSyncLevel = "disabled";` and
`listSyncTag = 0;` together. Omitting the setting leaves it unchanged.

## Filter an existing import list

Replace `Archive` with your Sonarr import list name. Use tag labels
from the **source** server. This also sets the language for imported shows.

```nix
--8<-- "examples/servarr/tv-import.nix"
```
