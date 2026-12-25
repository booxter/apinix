{
  services.audiobookshelf = {
    enable = true;

    apinix = {
      enable = true;
      provision.administrator = "owner";
      resources.users.owner.passwordFile = "/run/secrets/audiobookshelf-owner";
    };
  };
}
