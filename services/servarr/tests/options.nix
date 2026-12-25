{
  module,
  pkgs,
  runCommand,
}:
let
  # Partial updates can omit the implementation, bypassing its field types.
  acceptsPartial =
    fields:
    let
      system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
        system = "x86_64-linux";
        modules = [
          module
          { services.prowlarr.apinix.resources.indexer.sample = { inherit fields; }; }
        ];
      };
    in
    (builtins.tryEval (builtins.deepSeq system.config.services.prowlarr.apinix.resources true)).success;

in
assert acceptsPartial { port = 1234; };
assert !(acceptsPartial { password = "inline"; });
runCommand "check-servarr-options" { } "touch $out"
