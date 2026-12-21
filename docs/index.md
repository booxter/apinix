# Apinix

Manage application settings with NixOS, YAML or JSON. Apinix applies
your choices through the application's API and checks that they were saved.

For example, to show dates instead of “yesterday” in Radarr, set:

```nix
apinix.radarr.settings.ui.showRelativeDates = false;
```

Everything else stays as you set it in Radarr. If you change this option
in the web interface, the next run restores your choice from Nix.

[Get started on NixOS](getting-started.md){ .md-button .md-button--primary }

[Use YAML or JSON](standalone.md){ .md-button }

## Find a setting

Choose a service to see a working example and the options for each API
version. You can also search for a field by name, such as `showRelativeDates`.
