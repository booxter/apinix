{
  services.seerr = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/seerr-api-key";
      settings.main.applicationTitle = "Requests";
    };
  };
}
