{
  services.audiobookshelf.enable = true;
  apinix.audiobookshelf = {
    enable = true;
    provision.administrator = "owner";
    resources.users.owner.passwordFile = "/run/secrets/audiobookshelf-owner";
  };
}
