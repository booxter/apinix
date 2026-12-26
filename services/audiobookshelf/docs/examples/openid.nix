{
  services.audiobookshelf.enable = true;
  services.audiobookshelf.apinix = {
    enable = true;
    apiKeyFile = "/run/secrets/audiobookshelf";
    reconcileInterval = "15min";

    settings.authentication.authOpenIDAutoRegister = true;
    resources.users.alice.providedByOpenID = true;
    settings.email.ereaderDevices = [
      {
        name = "Alice's reader";
        email = "reader@example.org";
        availabilityOption = "specificUsers";
        userNames = [ "alice" ];
      }
    ];
  };
}
