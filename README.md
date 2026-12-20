# Apinix

Apinix turns upstream API schemas into typed NixOS settings and applies
declared values to running applications. The first target is Radarr's
media management configuration.

The NixOS service module remains responsible for installing and starting
the application. Apinix owns only the settings you declare.

## Radarr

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
}
```

Provision Radarr's existing API key as a plain text file at runtime.
The module expects the Radarr version recorded in the
[generated schema](services/servarr/schemas/radarr.json) and connects over loopback
on the configured port.

Apinix applies settings at boot. To check for drift and apply changes
on demand, run these commands as a user with access to the key and service.

```sh
apinix-radarr-preview
systemctl start apinix-radarr.service
```

Omit a setting or set it to `null` to leave its current value alone.
Removing a declaration does not reset the setting.
