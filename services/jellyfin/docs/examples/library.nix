{
  services.jellyfin.apinix.resources.libraries.Movies = {
    collectionType = "movies";
    libraryOptions.PathInfos = [ { Path = "/srv/movies"; } ];
  };
}
