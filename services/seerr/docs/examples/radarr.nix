{
  services.seerr.apinix.resources.radarr.movies = {
    hostname = "127.0.0.1";
    port = 7878;
    useSsl = false;
    apiKeyFile = "/run/secrets/radarr-api-key";
    activeProfileName = "Any";
    tags = [ "requested" ];
    activeDirectory = "/media/movies";
    minimumAvailability = "released";
    is4k = false;
    isDefault = true;
  };
}
