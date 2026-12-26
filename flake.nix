{
  description = "Declarative API configuration for NixOS";

  inputs.nixpkgs.url = "https://channels.nixos.org/nixpkgs-26.11/nixexprs.tar.zst";

  outputs =
    { nixpkgs, ... }:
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
      # Older NixOS releases may lack Apinix's build dependencies.
      runtimes = eachSystem (
        pkgs:
        nixpkgs.lib.mapAttrs (
          selectedFamily: _: (pkgs.callPackage ./python { inherit selectedFamily; }).runtime
        ) services
      );
      module = { pkgs, ... }: {
        imports = nixpkgs.lib.mapAttrsToList (_: family: family.module) services;
        _module.args.apinixRuntimes = runtimes.${pkgs.stdenv.hostPlatform.system};
      };
      dev = import ./nix/dev.nix;
      packagesFor = import ./nix/pkgs { inherit catalog module; };
    in
    {
      nixosModules.default = module;
      formatter = eachSystem (pkgs: (dev pkgs).formatter);
      devShells = eachSystem (pkgs: (dev pkgs).devShells);
      packages = eachSystem (pkgs: (packagesFor pkgs).packages);
      checks = eachSystem (
        pkgs:
        import ./nix/checks (
          packagesFor pkgs
          // {
            inherit pkgs module services;
            inherit (dev pkgs) lint;
          }
        )
      );
    };
}
