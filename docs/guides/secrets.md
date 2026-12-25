# Keep keys private

Put the application's API key in a file readable by root. Give Apinix
the absolute path as a **quoted string**:

```nix
services.radarr.apinix.apiKeyFile = "/run/secrets/radarr-api-key";
```

Use the key the application already accepts. Apinix reads this file
when it runs. A Nix path literal or an inline password could put the
secret in the Nix store.

## Passwords for other services

When configuring a connection, put public values in `fields` and the
paths to private values in `secretFiles`. Each file holds one value.
Apinix blocks inline values for fields the service marks as private or
shows as passwords. Some services show API keys as plain text. Use
`secretFiles.apiKey` for those too. Set each value in one place.

```nix
--8<-- "examples/servarr/webhook.nix"
```

To rotate the password, replace the file contents and [run Apinix](changes.md).
Some applications hide saved passwords. Apinix remembers a fingerprint of
the last successful write, so it can detect a new file value. It cannot
detect a password changed only in the web interface.
