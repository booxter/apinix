{
  pkgs,
  packages,
  services,
  schemas,
  module,
  lint,
}:
let
  familyChecks = pkgs.lib.concatMapAttrs (_: family: family.checks { inherit pkgs module; }) services;
  configured = pkgs.lib.filterAttrs (_: schema: schema ? translate) schemas;
  checkOptions = import ../lib/tests/schema.nix { inherit (pkgs) lib; };
  checkSchema =
    schema:
    let
      directory = ../. + "/${schema.directory}";
    in
    assert checkOptions directory;
    ''
      diff -ru ${directory} ${schema.package}
    '';
  # Walk the original captures independently of the generated options inventory.
  checkPublished =
    name: schema:
    let
      source = ../. + "/${schema.upstream.directory}/${pkgs.${name}.version}";
    in
    ''
      (
        cd ${source}
        for spec in **/openapi.json; do
          cmp "$spec" "${packages.docs}/api/${name}/$spec"
          test -s "${packages.docs}/api/${name}/$(dirname "$spec")/index.html"
        done
      )
    '';
  checkUpstream =
    schema:
    let
      inherit (schema) upstream;
      # A distinct derivation starts another server with fresh state.
      repeat = upstream.package.overrideAttrs (old: {
        name = "${old.name}-repeat";
      });
    in
    ''
      diff -qr ${upstream.package} ${repeat}
      diff -qr ${../. + "/${upstream.directory}"} ${upstream.package}
    '';
in
{
  inherit lint;
  runtime = packages.apinix;
  inherit (packages) docs;
  docs-openapi = pkgs.runCommand "check-published-openapi" { } ''
    shopt -s globstar failglob
    ${pkgs.lib.concatStringsSep "\n" (pkgs.lib.mapAttrsToList checkPublished configured)}
    touch "$out"
  '';
  docs-examples = import ./docs-examples.nix { inherit pkgs module services; };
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
  upstream = pkgs.runCommand "check-upstream" { } ''
    ${pkgs.lib.concatMapStringsSep "\n" checkUpstream (builtins.attrValues schemas)}
    touch "$out"
  '';
}
// (import ../python/checks.nix { inherit pkgs services; })
// familyChecks
