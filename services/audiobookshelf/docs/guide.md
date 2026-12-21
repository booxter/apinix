# Audiobookshelf

For an existing server, create an API key as an administrator. Copy it
when Audiobookshelf shows it and save it in the file named in the
[example](../services/audiobookshelf.md).

## Start a new server

Put the initial password in a private file. Apinix creates the owner on
private loopback and saves its key in `/var/lib/apinix-audiobookshelf-setup`.
Back up that directory with the server. If the key is lost, switch to
`apiKeyFile` with a new key.

```nix
--8<-- "examples/audiobookshelf/provision.nix"
```

## Share an audiobook library

Give Audiobookshelf access to the directory first. The example creates a
library and lets Alice listen to it. Existing passwords stay unchanged.

```nix
--8<-- "examples/audiobookshelf/library.nix"
```

Apinix matches libraries by name. It sets folders at creation and checks
them on later runs. Use Audiobookshelf to move folders. Removing a folder
can remove its indexed items.

## Connect other services

- Changes under `settings.authentication` restart Audiobookshelf.
  Keep local login enabled while testing OpenID Connect. Use
  `authOpenIDClientSecretFile` for the client secret and avoid debug
  logging during credential changes.
- Use `settings.email.passFile` for the SMTP password. Declaring
  `ereaderDevices` replaces the whole list. For `specificUsers`, supply
  at least one Audiobookshelf user ID.
- Apinix matches notification rules by event and optional library ID.
  Put the Apprise URLs in a JSON array in the file named by `urlsFile`.
- Apinix can create metadata providers and update existing API keys by
  name. Manage provider changes and new client keys in Audiobookshelf.
