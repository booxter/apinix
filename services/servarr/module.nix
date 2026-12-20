name:
{
  untested ? [ ],
}:
{
  config,
  lib,
  pkgs,
  utils,
  ...
}:
import ../../lib/service.nix
  {
    inherit name untested;
    versioned = true;
    adapter = "servarr";
    directory = ./schemas + "/${name}";
    url = "http://127.0.0.1:${toString config.services.${name}.settings.server.port}";
    credentials = lib.concatMap (
      entries:
      lib.concatMap (entry: builtins.attrValues (entry.secretFiles or { })) (builtins.attrValues entries)
    ) (builtins.attrValues config.apinix.${name}.resources);

    # Plugins and partial updates may bypass implementation-specific types.
    # Reject inline keys before the manifest can enter the store.
    validate = lib.mapAttrs (
      resource:
      lib.mapAttrs (
        key: entry:
        if entry ? fields.apiKey then throw "${name}.${resource}.${key}: use secretFiles.apiKey" else entry
      )
    );
  }
  {
    inherit
      config
      lib
      pkgs
      utils
      ;
  }
