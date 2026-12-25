{
  services.jellyfin.apinix.resources.scheduledTasks.DeleteCacheFiles.triggers = [
    {
      Type = "DailyTrigger";
      TimeOfDayTicks = 3 * 60 * 60 * 10000000;
    }
  ];
}
