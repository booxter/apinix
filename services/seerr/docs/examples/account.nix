{
  services.seerr.apinix.resources.users."alice@example.org" = {
    passwordFile = "/run/secrets/alice";
    permissions = 32;
    general = {
      username = "Alice";
      movieQuotaDays = 7;
      movieQuotaLimit = 5;
    };
    notifications.notificationTypes.email = 2;
  };
}
