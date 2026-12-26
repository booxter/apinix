Use the name shown in the app to update an existing entry. Keep
[passwords and API keys in files](/guides/secrets.md).

Set `settings.ui.firstDayOfWeek = "Monday";` to start the week on Monday.
Use the full English weekday name.

## Replace colons in Lidarr and Sonarr filenames

Enable `settings.naming.replaceIllegalCharacters` and set
`settings.naming.colonReplacementFormat = "Smart";` to turn `Artist: Title`
into `Artist - Title` and `12:30` into `12-30`. In Sonarr, choose `"Custom"`
to supply your own text in `settings.naming.customColonReplacementFormat`.
