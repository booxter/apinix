For an existing server, save the key from **Settings → General** in
the file you set with `apiKeyFile`.

## Set up a new server

To skip the wizard, give Apinix the credentials of an existing Jellyfin
administrator. Use HTTPS for a remote Jellyfin server.
Apinix reads the key through Seerr's administrator API.

```nix
--8<-- "examples/seerr/provision.nix"
```

Back up `/var/lib/apinix-seerr-setup` with Seerr. If setup stops after
connecting Jellyfin, finish the wizard manually. Remove `provision.jellyfin`
and set `apiKeyFile` to use the key from **Settings → General**.

## Connect Radarr

Use the connection name from Seerr to update an existing server.
A new name creates a connection. Use the exact quality profile name and
root folder from Radarr.

```nix
--8<-- "examples/seerr/radarr.nix"
```

Apinix looks up the profile directly on Radarr or Sonarr. Use HTTPS unless
the server is on loopback. If Apinix cannot reach it, supply both
`activeProfileName` and `activeProfileId`. The same applies to Sonarr's
`activeAnimeProfileName` and `activeAnimeProfileId`.

For an existing connection, you can set just the fields you want to change.

```nix
services.seerr.apinix.resources.radarr.movies.preventSearch = true;
```

## Override rules

This sends animation requests to another folder on the Radarr connection
named `movies`. Match the folder to your server.

```nix
--8<-- "examples/seerr/rule.nix"
```

Apinix matches rules by server and conditions. Changing the folder updates
the rule. Changing a condition can create a second rule and leave the old
one in place. Use Seerr to remove rules you no longer want.

## Users

Use the lowercase email address shown in Seerr. For a new local account,
supply a password file. Existing passwords stay unchanged. This example
gives Alice request permission and allows five movie requests per week.

```nix
--8<-- "examples/seerr/account.nix"
```

## Blocklist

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

## Change a schedule

Use the job ID and a cron schedule with seconds first. This example
checks downloads every five minutes.

```nix
services.seerr.apinix.resources.jobs.download-sync.schedule = "0 */5 * * * *";
```

## Network settings

Apinix restarts Seerr when it changes network settings.
If CSRF protection is enabled, set `services.seerr.apinix.url` to
your HTTPS address so Seerr's secure cookies can be sent.
