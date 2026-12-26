Already have a server? Create an API key as an administrator and save it
in the file named by `apiKeyFile`. Audiobookshelf shows the key only once.

## Start a new server

Put the owner's password in a private file before starting Audiobookshelf.

```nix
--8<-- "examples/audiobookshelf/provision.nix"
```

Back up `/var/lib/apinix-audiobookshelf-setup` with the server. If the owner
exists but the key is missing, revoke the lost key and replace
`provision.administrator` with `apiKeyFile` for a new key.

## Give Alice access to one library

Give Audiobookshelf read access to `/srv/audiobooks` first. This adds
the folder to **Audio** and limits Alice to that library.

```nix
--8<-- "examples/audiobookshelf/library.nix"
```

Existing passwords stay unchanged. Set `managePassword = true;` only if
you want to reset the password on the first run and whenever the file
changes. Changing the Apinix key or losing its credential state also
triggers a reset.

## Subscribe to a podcast

Download new episodes and keep up to ten. Give Audiobookshelf write access to
`/srv/podcasts`. Use a public feed URL because Nix stores it in the configuration.

```nix
--8<-- "examples/audiobookshelf/podcast.nix"
```

## Add a book to a collection and a playlist

Replace `your-library-item-id` with the book's ID. Include every book
you want to keep, in order. The playlist belongs to the account running Apinix.

```nix
--8<-- "examples/audiobookshelf/media.nix"
```

## Publish a book as an RSS feed

Use your server address and the book's library item ID. The feed slug
`stories` is public.

```nix
--8<-- "examples/audiobookshelf/feed.nix"
```

## Share a book without downloads

Store the link slug in a private file. To expire the link, set
`expiresAt` to a Unix timestamp in milliseconds.

```nix
--8<-- "examples/audiobookshelf/share.nix"
```

Changing an existing share or feed requires `replace = true;`. The old
link stops working even if creating the replacement fails.

## Send books to Alice's e-reader

Use your SMTP account and the device's email address. Include every
device you want to keep. This list replaces the existing one.

```nix
--8<-- "examples/audiobookshelf/email.nix"
```

## Wait for Alice's first OpenID login

If your OpenID Connect provider and SMTP settings are configured, use
this example in place of the local Alice account and device list above.
Use the username Audiobookshelf assigns at sign-in.

```nix
--8<-- "examples/audiobookshelf/openid.nix"
```

With `providedByOpenID = true`, Audiobookshelf creates Alice's account
when she signs in. Apinix applies authentication and mail settings right
away. It leaves the **entire device list** unchanged until every named
user exists. This also delays any removals from the list.

The next run applies Alice's declared account settings, device grants
and any API keys that reference her by name. The example checks every
15 minutes. To apply immediately after sign-in, run
`sudo systemctl start apinix-audiobookshelf.service`.

An undeclared missing username or a same-name account without an OpenID
link stops planning. If preview keeps reporting `waiting for OpenID login`
after sign-in, check the declared username. Omit `passwordFile` and leave
`managePassword` and `unlinkOpenID` disabled for OpenID users.

## Issue a client key

```nix
--8<-- "examples/audiobookshelf/key.nix"
```

Retrieve the token from `/var/lib/apinix-audiobookshelf/keys/reader`.
To rotate it, issue a key under a new name and switch clients first.

## Revoke an old key

Replace the old key's declaration with this one. Omitting it leaves the
key active. Revoking it leaves the saved token file in place.

```nix
--8<-- "examples/audiobookshelf/remove.nix"
```
