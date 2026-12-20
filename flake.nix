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

      module = import ./services/servarr;
      dev = import ./nix/dev.nix;
      packagesFor = import ./nix/packages.nix;
    in
    {
      nixosModules.default = module;
      formatter = eachSystem (pkgs: (dev pkgs).formatter);
      devShells = eachSystem (pkgs: (dev pkgs).devShells);
      packages = eachSystem packagesFor;
      checks = eachSystem (
        pkgs:
        import ./nix/checks.nix {
          inherit pkgs module;
          packages = packagesFor pkgs;
          inherit (dev pkgs) lint;
        }
      );
    };
}
