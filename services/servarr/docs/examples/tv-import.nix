{
  services.sonarr.apinix.resources.importlist.Archive = {
    implementation = "SonarrImport";
    fields.tagIds = [
      "family"
      "favorites"
    ];
    language = "Ukrainian";
  };
}
