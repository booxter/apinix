{
  services.radarr.apinix.resources.importlist.Archive = {
    implementation = "RadarrImport";
    fields.profileIds = [ "HD-1080p" ];
    fields.tagIds = [ "favorites" ];
  };
}
