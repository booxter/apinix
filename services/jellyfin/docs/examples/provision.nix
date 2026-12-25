{
  services.jellyfin = {
    enable = true;

    apinix = {
      enable = true;
      provision.administrator = "owner";
      resources.users.owner = {
        passwordFile = "/run/secrets/jellyfin-admin";
        policy.IsAdministrator = true;
      };
    };
  };
}
