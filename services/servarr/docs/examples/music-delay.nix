{
  services.lidarr.apinix.resources = {
    tag.prefer-usenet = { };
    delayprofile.music = {
      name = "Prefer Usenet";
      tagNames = [ "prefer-usenet" ];
      items = [
        {
          name = "Usenet";
          protocol = "UsenetDownloadProtocol";
          allowed = true;
          delay = 0;
        }
        {
          name = "Torrent";
          protocol = "TorrentDownloadProtocol";
          allowed = true;
          delay = 30;
        }
      ];
    };
  };
}
