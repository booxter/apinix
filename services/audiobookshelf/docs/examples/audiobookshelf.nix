{
  services.audiobookshelf.enable = true;
  apinix.audiobookshelf = {
    enable = true;
    apiKeyFile = "/run/secrets/audiobookshelf";
    settings.server = {
      backupSchedule = "15 4 * * *";
      backupsToKeep = 2;
    };
  };
}
