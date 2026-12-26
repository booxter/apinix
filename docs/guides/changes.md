# Preview and apply changes

Apinix runs when its systemd service starts, including at boot. By default
it leaves later changes alone until the next run.

## See what would change

```sh
sudo apinix-radarr-preview
```

Preview compares the **active NixOS configuration** with Radarr. It
doesn't see edits in your checkout until you switch configurations.
It lists what it would create or update without writing anything.

## Restore your settings

If you changed something in the web interface and want your Nix settings
back, run:

```sh
sudo systemctl start apinix-radarr.service
```

To keep the change instead, edit your Nix configuration. Remove the
setting or set it to `null` to stop managing it. Removing an entry
from Nix leaves it on the server.

## Correct drift automatically

Set a global interval for all enabled integrations or configure individual
services. Each service inherits the global interval unless you override it.

```nix
apinix.reconcileInterval = "15min";
services.jellyfin.apinix.reconcileInterval = "1h";
services.radarr.apinix.reconcileInterval = null;
```

Here Apinix checks Jellyfin hourly and Radarr only at boot and on demand.
Use a systemd time span such as `15min` or `1h`. The timer counts from the
end of each run, including manual runs.

Periodic runs undo changes to managed values. They can start a stopped
application or restart it when a setting requires a restart.

## If a run fails

```sh
sudo journalctl -b -u apinix-radarr.service
```

Apinix checks each write by reading the result back. If the server
rejects or ignores a change, earlier writes can still have succeeded.
Fix the reported problem and run preview again.
