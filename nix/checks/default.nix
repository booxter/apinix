{
  pkgs,
  packages,
  services,
  schemas,
  apis,
  inventory,
  pins,
  module,
  lint,
}:
let
  strictModule = {
    imports = [
      module
      ../ci/strict-versions.nix
    ];
  };
  familyChecks = pkgs.lib.concatMapAttrs (
    _: family:
    family.checks {
      inherit pkgs;
      module = strictModule;
    }
  ) services;
  upstreamChecks = pkgs.lib.mapAttrs' (
    name: schema:
    pkgs.lib.nameValuePair "upstream-${name}" (
      pkgs.runCommand "check-upstream-${name}" { } ''
        ${import ./capture.nix { inherit schema pins; }}
        touch "$out"
      ''
    )
  ) schemas;

  matches =
    name: schema:
    let
      pinned = builtins.attrNames pins.${name};
    in
    pkgs.lib.assertMsg (
      pinned == builtins.sort builtins.lessThan schema.versions
    ) "Pinned releases and upstream captures differ for ${name}";
in
assert pkgs.lib.assertMsg (
  builtins.attrNames pins == builtins.attrNames schemas
) "Pinned applications and registered applications differ";
assert builtins.all (name: matches name schemas.${name}) (builtins.attrNames schemas);
{
  inherit lint;
  compatibility =
    assert pkgs.lib.assertMsg (inventory.errors == [ ]) (
      pkgs.lib.concatStringsSep "\n" inventory.errors
    );
    import ./compatibility.nix { inherit pkgs; };
  releases = import ./releases.nix { inherit pkgs; };
  update = import ./update.nix { inherit pkgs schemas; };
  runtime = packages.apinix;
  wheels = import ./wheels.nix { inherit pkgs packages; };
  schema = import ./schema.nix { inherit pkgs schemas; };
  options = pkgs.callPackage ../../lib/tests/options.nix { };
  reconciliation = pkgs.callPackage ../../lib/tests/reconciliation.nix { };
  versions = pkgs.callPackage ../../lib/tests/versions.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${../../.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  upstreamChecks
  // {
    image = import ./image.nix { inherit pkgs packages; };
  }
)
// (import ./docs.nix {
  inherit pkgs services apis;
  inherit (packages) docs;
  module = strictModule;
})
// (import ../../python/checks.nix { inherit pkgs services; })
// (import ./validation { inherit pkgs services; })
// familyChecks
