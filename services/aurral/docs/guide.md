For an existing server, save the server API key in the file specified by `apiKeyFile`.

## Set up a new server

To skip the wizard, use this module on first boot. Apinix creates the
administrator and saves the API key before Aurral starts accepting connections.

```nix
--8<-- "examples/aurral/provision.nix"
```

Back up `/var/lib/apinix-aurral-setup` with Aurral. If the administrator
exists but the key is missing, remove `provision.administrator` and supply
the server key through `apiKeyFile`. A user's `passwordFile` is used only
at creation.

## Connect Lidarr

Add this to either example. NixOS installs the plugin and Apinix configures it.
The example assumes Lidarr runs on the same machine.

```nix
--8<-- "examples/aurral/lidarr.nix"
```

## Check API coverage

The **Discovered API** comes from Aurral's
typed routes. **NixOS options** show what Apinix can
manage. Playlists, account linking and plugin installation stay under your
control.
