{
  services.sonarr = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/sonarr-api-key";

      # Create a tag you can assign to a series.
      resources.tag.family = { };
    };
  };
}
