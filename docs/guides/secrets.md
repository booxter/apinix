# Keep keys private

Put the application's API key in a file readable by root. Give Apinix
the absolute path as a **quoted string**:

```nix
apinix.radarr.apiKeyFile = "/run/secrets/radarr-api-key";
```

Use the key the application already accepts. Apinix reads this file
when it runs. A Nix path literal or an inline password could put the
secret in the Nix store.

## Passwords for other services

When configuring a connection, put public values in `fields` and the
paths to private values in `secretFiles`. Each file holds one value.

```nix
apinix.radarr.resources.notification.local = {
  implementation = "Webhook";
  onGrab = true;
  fields.url = "http://127.0.0.1:9000/events";
  secretFiles.password = "/run/secrets/webhook-password";
};
```

To rotate the password, replace the file contents and [run Apinix](changes.md).
Some applications hide saved passwords. Apinix remembers a fingerprint of
the last successful write, so it can detect a new file value. It cannot
detect a password changed only in the web interface.
