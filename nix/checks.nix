{
  pkgs,
  packages,
  services,
  schemas,
  module,
  lint,
}:
let
  strictModule = {
    imports = [
      module
      ./strict-versions.nix
    ];
  };
  familyChecks = pkgs.lib.concatMapAttrs (
    _: family:
    family.checks {
      inherit pkgs;
      module = strictModule;
    }
  ) services;
  configured = pkgs.lib.filterAttrs (_: schema: schema ? translate) schemas;
  checkOptions = import ../lib/tests/schema.nix { inherit (pkgs) lib; };
  checkSchema =
    schema:
    let
      directory = ../. + "/${schema.directory}";
      versions = import ../lib/package-versions.nix { inherit (pkgs) lib; } directory;
      compare = version: ''
        diff -ru ${directory}/${version} ${
          schema.translate version (../. + "/${schema.upstream.directory}")
        }/${version}
      '';
    in
    assert pkgs.lib.assertMsg (
      versions == schema.versions
    ) "Upstream and schema releases differ for ${schema.name}";
    assert checkOptions directory;
    pkgs.lib.concatMapStringsSep "\n" compare versions;
  # Compare both the current URLs and each release's permanent URLs.
  checkPublished =
    name: schema:
    let
      apis = import ./pkgs/openapi.nix { inherit pkgs; } schema;
      compare = path: api: ''
        (
          cd ${api.package}
          for spec in **/openapi.json; do
            page="${packages.docs}/api/${path}/$(dirname "$spec")"
            ${pkgs.lib.optionalString api.original ''
              cmp "${api.source}/$spec" "$page/openapi.json"
              test -s "$page/index.html"
            ''}
            cmp "$spec" "$page/discovered/openapi.json"
            test -s "$page/discovered/index.html"
          done
        )
      '';
    in
    compare name apis.latest
    + pkgs.lib.concatStringsSep "\n" (
      pkgs.lib.mapAttrsToList (version: compare "${name}/${version}") apis.releases
    );
  checkUpstream =
    schema:
    import ./check-capture.nix {
      capture = schema.upstream.package;
      inherit (schema.upstream) directory;
      version = schema.packageVersion;
      compatibility = pins.${schema.name}.${schema.packageVersion}.compatibility or { };
      implementation = schema.implementation schema.packageVersion;
    };
  inherit (import ./releases/pins.nix { inherit pkgs; }) pins;
  inventory = import ./releases/compatibility.nix {
    inherit (pkgs) lib;
    inherit services schemas pins;
  };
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
    import ./tests/compatibility.nix { inherit pkgs; };
  releases = import ./tests/releases.nix { inherit pkgs; };
  update = import ./tests/update.nix { inherit pkgs schemas; };
  runtime = packages.apinix;
  wheels = import ./tests/wheels.nix { inherit pkgs packages; };
  inherit (packages) docs;
  docs-openapi = pkgs.runCommand "check-published-openapi" { } ''
    shopt -s globstar failglob
    ${pkgs.lib.concatStringsSep "\n" (pkgs.lib.mapAttrsToList checkPublished schemas)}
    touch "$out"
  '';
  docs-examples = import ./docs-examples.nix {
    inherit pkgs services;
    module = strictModule;
  };
  options = pkgs.callPackage ../lib/tests/options.nix { };
  versions = pkgs.callPackage ../lib/tests/versions.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${../.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';

  schema = pkgs.runCommand "check-schemas" { } ''
    ${pkgs.lib.concatMapStringsSep "\n" checkSchema (builtins.attrValues configured)}
    touch "$out"
  '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
  image = import ./tests/image.nix { inherit pkgs packages; };
  docs-browser =
    pkgs.runCommand "check-api-browser"
      {
        SITE = packages.docs;
        FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
        CHROMIUM = pkgs.lib.getExe pkgs.chromium;
        nativeBuildInputs = [ (pkgs.python3.withPackages (p: [ p.playwright ])) ];
      }
      ''
        export HOME="$TMPDIR"
        python ${./tests/api.py}
        touch "$out"
      '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  pkgs.lib.mapAttrs' (
    name: schema:
    pkgs.lib.nameValuePair "upstream-${name}" (
      pkgs.runCommand "check-upstream-${name}" { } ''
        ${checkUpstream schema}
        touch "$out"
      ''
    )
  ) schemas
)
// (import ../python/checks.nix { inherit pkgs services; })
// familyChecks
