{
  services.seerr = {
    enable = true;

    apinix = {
      enable = true;
      provision.jellyfin = {
        url = "http://127.0.0.1:8096";
        administrator = "owner";
        passwordFile = "/run/secrets/jellyfin-admin";
      };
    };
  };
}
