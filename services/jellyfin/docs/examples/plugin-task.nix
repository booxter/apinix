let
  languageTags = "e6ee25c2d12c4382a48c66ee9c1c33cb";
in
{
  services.jellyfin.apinix.resources = {
    plugins.${languageTags} = {
      name = "Language Tags";
      enabled = true;
    };
    scheduledTasks.LanguageTagsSetsRefreshLibraryTask = {
      providedByPlugin = languageTags;
      triggers = [
        {
          Type = "DailyTrigger";
          TimeOfDayTicks = 108000000000;
        }
      ];
    };
  };
}
