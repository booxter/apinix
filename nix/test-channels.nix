# Check the NixOS options and runtime dependencies provided by each channel.
let
  flake = builtins.getFlake (toString ../.);
  inherit (import ./channels.nix) stable multiverse;
  applications = builtins.attrNames (builtins.fromJSON (builtins.readFile ./releases.json));
  check =
    channel:
    let
      pkgs = multiverse.at channel;
      inherit (pkgs) lib;
      present = builtins.filter (name: pkgs ? ${name}) applications;
      system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
        system = "x86_64-linux";
        modules = [
          flake.nixosModules.default
          { apinix.strictVersions = true; }
          {
            boot.isContainer = true;
            system.stateVersion = lib.trivial.release;
            services = lib.genAttrs present (_: {
              enable = true;
            });
            apinix = lib.genAttrs present (name: {
              enable = true;
              apiKeyFile = "/run/${name}.key";
            });
          }
        ];
      };
    in
    {
      name = channel;
      value = system.config.system.build.toplevel.drvPath;
    };
in
builtins.listToAttrs (map check (stable ++ [ "tip" ]))
