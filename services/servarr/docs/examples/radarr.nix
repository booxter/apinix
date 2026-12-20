{
  services.radarr.enable = true;
  apinix.radarr = {
    enable = true;
    apiKeyFile = "/run/secrets/radarr-api-key";

    # Show dates instead of “yesterday”.
    settings.ui.showRelativeDates = false;
  };
}
