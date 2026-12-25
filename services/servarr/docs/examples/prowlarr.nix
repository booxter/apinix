{
  services.prowlarr = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/prowlarr-api-key";

      # Make a search profile you can select on an indexer.
      resources.appprofile.Manual = {
        enableRss = false;
        enableAutomaticSearch = false;
        enableInteractiveSearch = true;
      };
    };
  };
}
