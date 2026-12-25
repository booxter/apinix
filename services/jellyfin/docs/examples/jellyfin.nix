{
  services.jellyfin = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/jellyfin-api-key";
      settings.system.ServerName = "Home";
    };
  };
}
