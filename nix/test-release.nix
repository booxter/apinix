# Evaluate a single release so a matrix job only imports one historical nixpkgs.
{
  service,
  version,
  system ? "x86_64-linux",
}:
let
  flake = builtins.getFlake (toString ../.);
  pkgs = flake.inputs.nixpkgs.legacyPackages.${system};
  inherit (pkgs) lib;
  sources = import ./releases/pins.nix { inherit pkgs; };
  servicePkgs = sources.forRelease service version;
  family =
    lib.findSingle (candidate: builtins.hasAttr service (candidate.releases pkgs))
      (throw "Unknown application ${service}")
      (throw "Duplicate application ${service}")
      (builtins.attrValues (import ../services).configured);

  schema = (family.schemas pkgs pkgs).${service};
  verify = import ./check-capture.nix {
    inherit version;
    compatibility = sources.pins.${service}.${version}.compatibility or { };
    implementation = schema.implementation version;
    inherit (schema.upstream) directory;
    capture = schema.upstream.capture servicePkgs;
  };
  package = servicePkgs.${service};
  skipChecks = builtins.elem version (family.skipPackageChecks.${service} or [ ]);
  checks = family.checks {
    inherit pkgs service servicePkgs;
    module = {
      imports = [
        flake.nixosModules.default
        ./strict-versions.nix
      ];
      services.${service}.package =
        if skipChecks then package.overrideAttrs { doCheck = false; } else package;
    };
  };
  selected = lib.filterAttrs (name: _: name == service || lib.hasPrefix "${service}-" name) checks;
in
assert lib.assertMsg (selected != { }) "No integration tests for ${service} ${version}";
pkgs.runCommand "test-${service}-${version}" { tests = builtins.attrValues selected; } ''
  ${verify}
  touch "$out"
''
