{
  description = "Declarative API configuration for NixOS";

  inputs.nixpkgs.url = "https://channels.nixos.org/nixpkgs-26.11/nixexprs.tar.zst";

  outputs =
    { self, nixpkgs }:
    let
      eachSystem =
        f:
        nixpkgs.lib.genAttrs [
          "x86_64-linux"
          "aarch64-linux"
          "aarch64-darwin"
        ] (system: f nixpkgs.legacyPackages.${system});

      tools =
        pkgs: with pkgs; [
          nixfmt
          statix
          ruff
        ];
    in
    {
      formatter = eachSystem (
        pkgs:
        pkgs.writeShellApplication {
          name = "apinix-format";
          runtimeInputs = tools pkgs;
          text = ''
            find . -name '*.nix' -exec nixfmt {} +
            statix check
            ruff format
            ruff check
          '';
        }
      );

      devShells = eachSystem (pkgs: {
        default = pkgs.mkShell { packages = tools pkgs; };
      });

      packages = eachSystem (pkgs: {
        radarr-schema = pkgs.callPackage ./services/radarr/schema.nix { };
      });

      checks = eachSystem (pkgs: {
        schema = pkgs.runCommand "check-radarr-schema" { } ''
          diff -u ${./services/radarr/schema.json} ${
            self.packages.${pkgs.stdenv.hostPlatform.system}.radarr-schema
          }
          touch "$out"
        '';
        lint = pkgs.runCommand "apinix-lint" { nativeBuildInputs = tools pkgs; } ''
          cd ${./.}
          find . -name '*.nix' -exec nixfmt --check {} +
          statix check
          ruff format --no-cache --check
          ruff check --no-cache
          touch "$out"
        '';
      });
    };
}
