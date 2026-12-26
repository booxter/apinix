{
  services.sonarr.apinix.resources.qualityprofile.Web = {
    upgradeAllowed = true;
    cutoff = "WEB 1080p";
    items = [
      {
        name = "WEB 720p";
        allowed = true;
      }
      {
        name = "WEB 1080p";
        allowed = true;
      }
    ];
  };
}
