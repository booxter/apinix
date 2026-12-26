{
  services.seerr.apinix.resources.users."alice@example.org" = {
    passwordFile = "/run/secrets/alice";
    permissions = [ "REQUEST" ];
    general = {
      username = "Alice";
      movieQuotaDays = 7;
      movieQuotaLimit = 5;
    };
    notifications.notificationTypes.email = [
      "MEDIA_APPROVED"
      "MEDIA_AVAILABLE"
    ];
  };
}
