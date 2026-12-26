{
  services.aurral.apinix.resources = {
    libraryFolders."/srv/music" = { };
    users.alice = {
      role = "user";
      passwordFile = "/run/secrets/alice-password";
      permissions.addAlbum = false;
    };
  };
}
