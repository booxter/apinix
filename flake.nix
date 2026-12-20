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
          nixfmt-tree
          statix
          ruff
        ];
    in
    {
      nixosModules.default = import ./services/radarr;

      formatter = eachSystem (
        pkgs:
        pkgs.writeShellApplication {
          name = "apinix-format";
          runtimeInputs = tools pkgs;
          text = ''
            treefmt --tree-root "$PWD" .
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
        apinix = pkgs.callPackage ./runtime { };
        radarr-schema = pkgs.callPackage ./services/radarr/schema.nix { };
        update-schemas = pkgs.writeShellApplication {
          name = "update-schemas";
          runtimeInputs = [ pkgs.coreutils ];
          text = ''
            install -m644 ${
              self.packages.${pkgs.stdenv.hostPlatform.system}.radarr-schema
            } services/radarr/schema.json
          '';
        };
      });

      checks = eachSystem (
        pkgs:
        {
          actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
            cp -R ${./.github} .github
            GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
            touch "$out"
          '';
          runtime = self.packages.${pkgs.stdenv.hostPlatform.system}.apinix;
          options = pkgs.callPackage ./lib/test-options.nix { };
          schema = pkgs.runCommand "check-radarr-schema" { } ''
            diff -u ${./services/radarr/schema.json} ${
              self.packages.${pkgs.stdenv.hostPlatform.system}.radarr-schema
            }
            touch "$out"
          '';
          lint = pkgs.runCommand "apinix-lint" { nativeBuildInputs = tools pkgs; } ''
            cp -R ${./.} source
            chmod -R u+w source
            cd source
            export HOME="$TMPDIR"
            treefmt --tree-root "$PWD" --fail-on-change .
            statix check
            ruff format --no-cache --check
            ruff check --no-cache
            touch "$out"
          '';
        }
        // pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
          radarr = import ./services/radarr/tests {
            inherit pkgs;
            module = self.nixosModules.default;
          };
        }
      );
    };
}
