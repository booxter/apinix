{
  services.aurral = {
    enable = true;
    environment.LIBRARY_FOLDER = "/var/lib/aurral-music";

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/aurral-api-key";
      settings.server.dateTimeFormat = "day-first";
    };
  };
}
