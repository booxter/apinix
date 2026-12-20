{
  services.seerr.enable = true;
  apinix.seerr = {
    enable = true;
    apiKeyFile = "/run/secrets/seerr-api-key";
    settings.main.applicationTitle = "Requests";
  };
}
