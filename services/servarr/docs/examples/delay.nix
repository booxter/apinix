{
  services.sonarr.apinix.resources = {
    tag.priority = { };
    delayprofile.default = {
      tagNames = [ ];
      torrentDelay = 15;
    };
    delayprofile.fast = {
      tagNames = [ "priority" ];
      enableTorrent = true;
      enableUsenet = true;
      preferredProtocol = "usenet";
      order = 1;
    };
  };
}
