# Seerr

Finish Seerr's setup wizard first. Save its API key from **Settings → General**
in the file named by [the example](../services/seerr.md).

## Connect Radarr

Use the connection name from Seerr to update an existing server.
A new name creates a connection. Match the profile ID, profile name and
root folder to your Radarr server.

```nix
--8<-- "examples/seerr/radarr.nix"
```

For an existing connection, you can set just the fields you want to change.

```nix
apinix.seerr.resources.radarr.movies.preventSearch = true;
```

## Change a schedule

Use the job ID and a cron schedule with seconds first. This example
checks downloads every five minutes.

```nix
apinix.seerr.resources.jobs.download-sync.schedule = "0 */5 * * * *";
```

## Network settings

Apinix restarts Seerr when it changes network settings.
If CSRF protection is enabled, set `apinix.seerr.url` to
your HTTPS address so Seerr's secure cookies can be sent.
