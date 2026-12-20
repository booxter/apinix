# Apinix

Apinix turns upstream API schemas into typed NixOS settings and applies
declared values to running applications.

The NixOS service module remains responsible for installing and starting
the application. Apinix owns only the settings you declare.

## Supported settings

Each application links to its generated schema. The installed version
must match the version in that file.

| Application | API | Nix option |
| --- | --- | --- |
| [Lidarr](services/servarr/schemas/lidarr.json) | v1 | `apinix.lidarr.settings.mediamanagement` |
| [Prowlarr](services/servarr/schemas/prowlarr.json) | v1 | `apinix.prowlarr.settings.ui` |
| [Radarr](services/servarr/schemas/radarr.json) | v3 | `apinix.radarr.settings.mediamanagement` |
| [Sonarr](services/servarr/schemas/sonarr.json) | v3 | `apinix.sonarr.settings.mediamanagement` |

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
