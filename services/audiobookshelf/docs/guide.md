For an existing server, create an API key as an administrator. Copy it
when Audiobookshelf shows it and save it in the file specified by `apiKeyFile`.

## Start a new server

Put the initial password in a private file. Apinix creates the owner on
private loopback and saves its key in `/var/lib/apinix-audiobookshelf-setup`.
Back up that directory with the server.

```nix
--8<-- "examples/audiobookshelf/provision.nix"
```

If the owner exists but the key is missing, remove `provision.administrator`
and set `apiKeyFile`. Audiobookshelf only shows each key once. If you lost
the key, revoke it and create a replacement.

## Share an audiobook library

Give Audiobookshelf access to the directory first. The example creates a
library and lets Alice listen to it. Existing passwords stay unchanged.

```nix
--8<-- "examples/audiobookshelf/library.nix"
```

Apinix adds missing folders and keeps the others. Use `removeFolders`
only when you want to remove the listed paths and their indexed items.
Keep at least one folder.

Set `managePassword = true;` to apply changes to an existing user's
`passwordFile`. The first run resets the password. Changing the Apinix
key or losing its credential state also triggers a reset. To disconnect
an account from OpenID, set `unlinkOpenID = true;`.

## Subscribe to a podcast

Replace the example URL and give Audiobookshelf write access to
`/srv/podcasts`. The subscription key is the absolute directory for
the show. Use a public feed URL because Nix stores it in the configuration.

```nix
--8<-- "examples/audiobookshelf/podcast.nix"
```

## Organize and publish books

Replace the library item ID with one from your server. Collections and
playlists use unique names. Playlists belong to the account running Apinix.
Giving a list of members sets the entire order and membership. Omit it
to keep existing members.

```nix
--8<-- "examples/audiobookshelf/media.nix"
```

RSS feeds can target a `libraryItem`, `collection` or `series` by ID.
The feed slug is public. Book shares use a private file containing the
link slug. Set `expiresAt` to a Unix timestamp in milliseconds or use
`0` for no expiry. Audiobookshelf has no authenticated read for episode shares.
To change an existing feed or share, set `replace = true;`. The server
must close the old link first. If creation fails, the old link is gone.

## Issue a client key

```nix
--8<-- "examples/audiobookshelf/key.nix"
```

The token is saved once in `/var/lib/apinix-audiobookshelf/keys/reader`.
Use a new name to rotate it. Switch clients to the new token before
setting `resources.apiKeys.reader = { absent = true; };` for the old one.
Revoking the key leaves the saved file in place.

## Remove an entry

Omitting an entry leaves it alone. Use `absent = true;` with just its
identity to remove it. For notification rules, keep the event and any
library ID. Removing a library or podcast can discard indexed data.

## Connect other services

- Changes under `settings.authentication` restart Audiobookshelf.
  Keep local login enabled while testing OpenID Connect. Use
  `authOpenIDClientSecretFile` for the client secret and avoid debug
  logging during credential changes.
- Use `settings.email.passFile` for the SMTP password. Declaring
  `ereaderDevices` replaces the whole list. For `specificUsers`, supply
  at least one name in `userNames` or one ID in `users`.
- Apinix matches notification rules by event and optional library ID.
  Put the Apprise URLs in a JSON array in the file named by `urlsFile`.
- Before changing a metadata provider, move libraries off it. Set
  `replace = true;` and supply its URL and media type.
