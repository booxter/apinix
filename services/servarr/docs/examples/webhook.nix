{
  services.radarr.apinix.resources.notification.local = {
    implementation = "Webhook";
    onGrab = true;
    fields.url = "http://127.0.0.1:9000/events";
    secretFiles.password = "/run/secrets/webhook-password";
  };
}
