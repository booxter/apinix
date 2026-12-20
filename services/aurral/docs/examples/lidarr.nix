{ pkgs, ... }:
{
  services.aurral.plugins = [ pkgs.aurralPlugins.lidarr ];
  apinix.aurral.resources.plugins.lidarr = {
    enabled = true;
    capabilities.downloadSource = true;
    settings = {
      url = "http://127.0.0.1:8686";
      apiKeyFile = "/run/secrets/lidarr-api-key";
    };
  };
}
