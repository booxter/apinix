{
  services.lidarr.apinix.resources.downloadclient.Torrents = {
    implementation = "QBittorrent";
    enable = true;
    fields = {
      host = "127.0.0.1";
      port = 8080;
      useSsl = false;
      musicCategory = "music";
    };
    secretFiles = {
      username = "/run/secrets/qbittorrent-user";
      password = "/run/secrets/qbittorrent-password";
    };
  };
}
