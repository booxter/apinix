For an existing server, create an API key in the Jellyfin dashboard.
Save it in the file specified by `apiKeyFile`.

## New server

To skip the wizard, use this module on a fresh installation. Put the
administrator password in a private file before the first start.

```nix
--8<-- "examples/jellyfin/provision.nix"
```

Apinix runs setup on private loopback and saves its key under
`/var/lib/apinix-jellyfin-setup`. Keep this directory with your server
backups. If setup stops after creating the administrator, finish the wizard
manually. Remove `provision.administrator` and supply `apiKeyFile` using
a key from the dashboard.

## Limit trickplay processing

Use four threads to generate preview images for the seek bar.

```nix
--8<-- "examples/jellyfin/trickplay.nix"
```

If you manage encoding settings here, leave
`services.jellyfin.forceEncodingConfig` disabled so NixOS won't overwrite
them when Jellyfin starts.

## Libraries

Create the directory first and give Jellyfin read access.

```nix
--8<-- "examples/jellyfin/library.nix"
```

The key is the library name. For an existing library, you can leave out
`collectionType` and change individual options. Lists replace the previous
list, so include every path you want to keep.

## Users

Give Alice access to Movies and put it first on her home screen.

```nix
--8<-- "examples/jellyfin/user.nix"
```

Use the name of a library that already exists or one you're declaring in
the same configuration. Set `EnableAllFolders = false` to restrict access
to the listed libraries.

Apinix uses `passwordFile` only when creating the account. You can omit it
for an existing user. Changing the file won't reset their password.

## Scheduled tasks

This runs the cache cleanup at 03:00. Jellyfin counts time in ticks
of 100 nanoseconds. An empty list removes all triggers from that task.

```nix
--8<-- "examples/jellyfin/schedule.nix"
```

## Plugins

Use the plugin ID in lowercase without hyphens. This example configures
the bundled AudioDB plugin.

```nix
--8<-- "examples/jellyfin/plugin.nix"
```

For private settings, point `configurationFile` at a JSON file from your
secret manager. Set `name` to the package name to install a missing plugin
from your configured repositories. Use `enabled` to enable or disable it.

For tasks registered by a plugin, set `providedByPlugin` to its declared
ID. For example, with the Language Tags repository already configured:

```nix
--8<-- "examples/jellyfin/plugin-task.nix"
```

Apinix defers a missing task only while its plugin is being installed or
enabled. Once the plugin is active, a missing task fails reconciliation.
Jellyfin does not report task ownership, so check the ID and task key.

At the default local URL the NixOS unit restarts Jellyfin when requested
and reapplies the declaration. It allows up to two restarts for installation
and activation. With other URLs or the standalone CLI, restart Jellyfin
and reapply when prompted.

## Create an API key for Seerr

```nix
--8<-- "examples/jellyfin/key.nix"
```

Copy the token from the Jellyfin dashboard. Apinix won't print or revoke it.
