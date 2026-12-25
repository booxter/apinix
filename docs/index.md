# Apinix

!!! warning
    Apinix is under active development. We may merge breaking changes into
    `main` without prior notice. Pin a release or commit and review changes
    before upgrading.

Manage application settings with the NixOS module or the standalone CLI.
Apinix applies your choices through each application's API and checks
that they were saved.

For example, here's how to show dates instead of “yesterday” in Radarr.

=== "NixOS"

    ```nix
    services.radarr.apinix.settings.ui.showRelativeDates = false;
    ```

=== "Standalone CLI"

    ```yaml
    settings:
      ui:
        showRelativeDates: false
    ```

If you change this setting in Radarr, the next apply restores your choice.
Other settings stay as you left them.

[Get started on NixOS](getting-started.md){ .md-button .md-button--primary }
[Use the standalone CLI](standalone.md){ .md-button }

## Find a setting

Choose a service to see a working example and the options for each API
version. You can also search for a field by name, such as `showRelativeDates`.
