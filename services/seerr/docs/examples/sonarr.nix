{
  services.seerr.apinix.resources.sonarr.shows = {
    hostname = "127.0.0.1";
    port = 8989;
    useSsl = false;
    apiKeyFile = "/run/secrets/sonarr-api-key";
    activeProfileName = "Any";
    activeDirectory = "/media/tv";
    activeAnimeProfileName = "Anime";
    tags = [ "requested" ];
    animeTags = [ "anime" ];
    activeAnimeDirectory = "/media/anime";
    enableSeasonFolders = true;
    is4k = false;
    isDefault = true;
  };
}
