{
  services.aurral = {
    enable = true;
    environment.LIBRARY_FOLDER = "/var/lib/aurral-music";

    apinix = {
      enable = true;
      provision.administrator = "owner";
      resources.users.owner = {
        role = "admin";
        passwordFile = "/run/secrets/aurral-owner";
      };
    };
  };
}
