{
  services.jellyfin.enable = true;
  apinix.jellyfin = {
    enable = true;
    apiKeyFile = "/run/secrets/jellyfin-api-key";
    settings.system.ServerName = "Home";
  };
}
