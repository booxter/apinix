# Apinix

Keep application settings in your NixOS configuration. Apinix applies them
at boot and checks that the application saved them.

For example, to show dates instead of “yesterday” in Radarr, set:

```nix
apinix.radarr.settings.ui.showRelativeDates = false;
```

Everything else stays as you set it in Radarr. If you change this option
in the web interface, the next run restores your choice from Nix.

[Get started](getting-started.md){ .md-button .md-button--primary }

## Find a setting

Choose a service to see a working example and the options for each API
version. You can also search for a field by name, such as `showRelativeDates`.
