# Apinix

Apinix turns upstream API schemas into typed NixOS settings and applies
declared values to running applications. The first target is Radarr's
media management configuration.

The NixOS service module remains responsible for installing and starting
the application. Apinix owns only the settings you declare.
