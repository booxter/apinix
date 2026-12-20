# Preview and apply changes

Apinix runs when its systemd service starts, including at boot. It does
not keep watching the application.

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

## If a run fails

```sh
sudo journalctl -b -u apinix-radarr.service
```

Apinix checks each write by reading the result back. If the server
rejects or ignores a change, earlier writes can still have succeeded.
Fix the reported problem and run preview again.
