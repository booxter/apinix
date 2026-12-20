{
  lidarr = {
    # Lidarr derives includeAlbumTitle from the naming format.
    preferred.naming = "renameTracks";
    quality = "MP3-320";
  };

  # NixOS pins updateAutomatically and updateMechanism in the environment.
  sonarr.preferred.update = "branch";
  prowlarr = {
    watchFolder = false;
    indexerTemplate = "Generic Newznab";
  };
  radarr.importList = url: {
    implementation = "StevenLuImport";
    enabled = false;
    fields.link = url;
  };
}
