{
  description = "Declarative API configuration for NixOS";

  inputs.nixpkgs.url = "https://channels.nixos.org/nixpkgs-26.11/nixexprs.tar.zst";

  outputs =
    { self, nixpkgs, ... }:
    let
      eachSystem =
        f:
        nixpkgs.lib.genAttrs [
          "x86_64-linux"
          "aarch64-linux"
          "aarch64-darwin"
        ] (system: f nixpkgs.legacyPackages.${system});

      catalog = import ./services;
      services = catalog.configured;
      module = { pkgs, ... }: {
        imports = nixpkgs.lib.mapAttrsToList (_: family: family.module) services;
        # Older NixOS releases may lack Apinix's build dependencies.
        _module.args.apinixRuntime = self.packages.${pkgs.stdenv.hostPlatform.system}.apinix;
      };
      dev = import ./nix/dev.nix;
      packagesFor = import ./nix/packages.nix { inherit catalog module; };
    in
    {
      nixosModules.default = module;
      formatter = eachSystem (pkgs: (dev pkgs).formatter);
      devShells = eachSystem (pkgs: (dev pkgs).devShells);
      packages = eachSystem (pkgs: (packagesFor pkgs).packages);
      checks = eachSystem (
        pkgs:
        import ./nix/checks.nix {
          inherit pkgs module services;
          inherit (packagesFor pkgs) packages schemas;
          inherit (dev pkgs) lint;
        }
      );
    };
}
