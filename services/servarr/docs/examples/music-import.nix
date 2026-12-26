{
  services.lidarr.apinix.resources.importlist.Archive = {
    implementation = "LidarrImport";
    fields.profileIds = [ "Lossless" ];
    fields.tagIds = [ "favorites" ];
  };
}
