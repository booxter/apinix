For an existing server, save the key from **Settings → General** in
the file you set with `apiKeyFile`.

## Set up a new server

To skip the wizard, give Apinix the credentials of an existing Jellyfin
administrator. Use HTTPS for a remote Jellyfin server.

```nix
--8<-- "examples/seerr/provision.nix"
```

Back up `/var/lib/apinix-seerr-setup` with Seerr. If setup stops after
connecting Jellyfin, finish the wizard manually. Remove `provision.jellyfin`
and set `apiKeyFile` to use the key from **Settings → General**.

## Enable library sync

Sync the library list in Seerr first. Apinix looks up each name on the
selected server. If two libraries on that server share a name, omit
`name` and use the library ID as the entry key.

```nix
--8<-- "examples/seerr/libraries.nix"
```

## Connect Radarr

Use the profile name, tag labels and root folder from Radarr. Apinix needs
direct access to look up profiles and tags. Use HTTPS outside loopback.

```nix
--8<-- "examples/seerr/radarr.nix"
```

To stop automatic searches, use the existing connection's name in
place of `movies`. Leave the other settings out.

```nix
--8<-- "examples/seerr/search.nix"
```

## Send anime to a separate Sonarr folder

Use your Sonarr profile names, tag labels and root folders. Choose regular
and anime tags independently. Omit the two `activeAnime` settings to use
the same profile and folder for all shows.

```nix
--8<-- "examples/seerr/sonarr.nix"
```

## Route animation requests to another folder

Choose a folder, quality profile and tags from the `movies` connection above.
The rule's profile applies independently of the connection default.
Omit `profileName` to leave the rule's profile unmanaged. Use tag labels
from the selected connection or `[ ]` to clear the rule's tags.

```nix
--8<-- "examples/seerr/rule.nix"
```

Select one Radarr or Sonarr connection. Apinix looks up movie genres for
Radarr and TV genres for Sonarr. Use English genre names even if Seerr
displays another language. A request matches any listed genre. Omit
`genre` or use `[ ]` for all genres.

Use lowercase Seerr emails to limit the rule to specific users. Their order
doesn't matter. Omit `userEmails` or set it to `[ ]` for all users.

Changing a condition can create a second rule. Remove obsolete rules in Seerr.

## Limit Alice to five movie requests a week

Use the lowercase email address shown in Seerr. The password file is
only needed for a new local account.

```nix
--8<-- "examples/seerr/account.nix"
```

Use `settings.main.defaultPermissions` for new accounts. Set `permissions`
on an individual account to replace its permissions. Both accept a list of
Seerr permission names or a numeric mask. Use `[ ]` to clear all permissions.

Choose events per user under `notifications.notificationTypes`. For a
server-wide agent, use its `types` setting, for example
`settings.notificationsTelegram.types = [ "MEDIA_PENDING" "MEDIA_FAILED" ];`
Both forms also accept a numeric mask. An empty list sets the mask to zero.

## Block a movie

Replace the example TMDB ID and email before applying. Seerr marks the
title as blocked. Removing this entry from Nix leaves the block in place.

```nix
--8<-- "examples/seerr/blocklist.nix"
```

## Discover page

This puts Trending first, followed by a custom search. Other sliders keep
their relative order after yours. Apinix matches sliders by type and title.
Renaming a custom slider creates another one.

```nix
--8<-- "examples/seerr/discover.nix"
```

## Set the priority of ntfy notifications

Use the priority label from Seerr's ntfy settings or its number from 1 to 5.
Gotify takes a numeric priority. Omit either priority to keep the saved value.

```nix
--8<-- "examples/seerr/priority.nix"
```

## Check downloads every five minutes

The first cron field is seconds.

```nix
--8<-- "examples/seerr/schedule.nix"
```

## Connect to Seerr over HTTPS

Use your HTTPS address if Seerr has CSRF protection enabled.

```nix
--8<-- "examples/seerr/network.nix"
```
