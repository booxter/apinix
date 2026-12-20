# Aurral

For an existing server, save the server API key in the file named in
[the example](../services/aurral.md).

Older releases using Express support the date format and download clients.
Complete their setup wizard first. Select your package on the options page
to see which settings are available.

## Set up a new server

To skip the wizard, use this module on first boot. Apinix creates the
administrator and saves the API key before Aurral starts accepting connections.

```nix
--8<-- "examples/aurral/provision.nix"
```

Back up `/var/lib/apinix-aurral-setup` with Aurral. If the key is lost,
switch to `apiKeyFile`. A user's `passwordFile` is used only at creation.

## Connect Lidarr

Add this to either example. NixOS installs the plugin and Apinix configures it.
The example assumes Lidarr runs on the same machine.

```nix
--8<-- "examples/aurral/lidarr.nix"
```

## Check API coverage

The [discovered API](../api/aurral/discovered/index.md) comes from Aurral's
typed routes. The [options](../options/aurral/index.md) show what Apinix can
manage. Playlists, account linking and plugin installation stay under your
control.
