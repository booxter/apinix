name:
{
  untested ? [ ],
}:
{ config, lib, ... }:
{
  imports = [
    (import ../../lib/service.nix {
      inherit name untested;
      versioned = true;
      adapter = "servarr";
      directory = ./schemas + "/${name}";
      url = "http://127.0.0.1:${toString config.services.${name}.settings.server.port}";
    })
  ];

  # Plugins and partial updates may bypass implementation-specific types.
  # Reject inline keys before the manifest can enter the store.
  options.apinix.${name}.resources = lib.mkOption {
    apply = lib.mapAttrs (
      resource:
      lib.mapAttrs (
        key: entry:
        if entry ? fields.apiKey then throw "${name}.${resource}.${key}: use secretFiles.apiKey" else entry
      )
    );
  };
}
