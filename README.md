# Apinix

Apinix turns upstream API schemas into typed NixOS settings and applies
declared values to running applications.

The NixOS service module remains responsible for installing and starting
the application. Apinix owns only the settings you declare.

## Supported settings

Use `apinix.<application>.settings.<section>.<field>`. The generated
schemas list the available sections and fields for [Lidarr](services/servarr/schemas/lidarr.json),
[Prowlarr](services/servarr/schemas/prowlarr.json), [Radarr](services/servarr/schemas/radarr.json)
and [Sonarr](services/servarr/schemas/sonarr.json). Each installed application
must match the version in its schema.

Schema regeneration discovers Servarr configuration sections with both
read and update endpoints. Apinix skips sections without writable fields
and excludes `host` because it contains credentials and connection settings.

## NixOS example

Add a local checkout to your flake inputs, adjusting the path as needed.

```nix
inputs.apinix.url = "path:/absolute/path/to/apinix";
```

Include the following entries in your existing `nixosSystem` modules list,
with `apinix` in scope from the flake outputs function.

```nix
apinix.nixosModules.default
{
  services.radarr.enable = true;
  apinix.radarr = {
    enable = true;
    apiKeyFile = "/run/secrets/radarr-api-key";
    settings.ui.showRelativeDates = false;
    settings.mediamanagement = {
      copyUsingHardlinks = true;
      recycleBinCleanupDays = 14;
    };
  };

  services.prowlarr.enable = true;
  apinix.prowlarr = {
    enable = true;
    apiKeyFile = "/run/secrets/prowlarr-api-key";
    settings.ui.showRelativeDates = false;
  };
}
```

Provision each application's existing API key as a plain text file at
runtime. Apinix connects over loopback on the service's configured port.

Apinix applies settings at boot. To check for drift and apply changes
on demand, substitute the application name in these Radarr commands.

```sh
apinix-radarr-preview
systemctl start apinix-radarr.service
```

Omit a setting or set it to `null` to leave its current value alone.
Removing a declaration does not reset the setting.

Apinix validates the full declaration before writing. It applies sections
one at a time and checks each update by reading it back. If the server
rejects a later update, earlier changes remain in effect.
