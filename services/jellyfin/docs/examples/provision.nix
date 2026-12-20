{
  services.jellyfin.enable = true;
  apinix.jellyfin = {
    enable = true;
    provision.administrator = "owner";
    resources.users.owner = {
      passwordFile = "/run/secrets/jellyfin-admin";
      policy.IsAdministrator = true;
    };
  };
}
