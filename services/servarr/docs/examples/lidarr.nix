{
  services.lidarr.enable = true;
  apinix.lidarr = {
    enable = true;
    apiKeyFile = "/run/secrets/lidarr-api-key";

    # Open albums automatically on the artist page.
    settings.ui.expandAlbumByDefault = true;
  };
}
