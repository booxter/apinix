{
  apinix.jellyfin.resources.users.alice = {
    passwordFile = "/run/secrets/alice-password";
    policy = {
      EnableAllFolders = false;
      enabledFolderNames = [ "Movies" ];
    };
    configuration.orderedViewNames = [ "Movies" ];
  };
}
