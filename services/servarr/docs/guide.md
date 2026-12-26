Use the name shown in the app to update an existing entry. Keep
[passwords and API keys in files](/guides/secrets.md).

Set `settings.ui.firstDayOfWeek = "Monday";` to start the week on Monday.
Use the full English weekday name.

## Select indexer categories

In Radarr, Sonarr and Lidarr, use the exact names shown for a Newznab or
Torznab indexer. Sonarr also accepts names in `fields.animeCategories`.

```nix
services.sonarr.apinix.resources.indexer.Archive = {
  implementation = "Newznab";
  fields.baseUrl = "https://news.example.org";
  secretFiles.apiKey = "/run/secrets/news-api-key";
  fields.categories = [ "TV" ];
};
```

Preview and apply ask the app for that indexer's choices. The app can
return cached or default categories when the indexer is offline. Unknown
or duplicate names stop planning.

## Replace colons in Lidarr and Sonarr filenames

Enable `settings.naming.replaceIllegalCharacters` and set
`settings.naming.colonReplacementFormat = "Smart";` to turn `Artist: Title`
into `Artist - Title` and `12:30` into `12-30`. In Sonarr, choose `"Custom"`
to supply your own text in `settings.naming.customColonReplacementFormat`.
