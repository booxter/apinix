{
  services.audiobookshelf.apinix.settings.email = {
    host = "smtp.example.org";
    port = 465;
    secure = true;
    user = "books@example.org";
    passFile = "/run/secrets/smtp-password";
    fromAddress = "books@example.org";
    ereaderDevices = [
      {
        name = "Alice's reader";
        email = "reader@example.org";
        availabilityOption = "specificUsers";
        userNames = [ "alice" ];
      }
    ];
  };
}
