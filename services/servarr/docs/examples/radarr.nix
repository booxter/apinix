{
  services.radarr = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/radarr-api-key";

      # Show dates instead of “yesterday”.
      settings.ui.showRelativeDates = false;
    };
  };
}
