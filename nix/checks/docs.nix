{
  pkgs,
  docs,
  services,
  module,
  apis,
}:
let
  # Compare both the current URLs and each release's permanent URLs.
  checkPublished =
    name:
    { latest, releases }:
    let
      compare = path: api: ''
        (
          cd ${api.package}
          for spec in **/openapi.json; do
            page="${docs}/api/${path}/$(dirname "$spec")"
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
    compare name latest
    + pkgs.lib.concatStringsSep "\n" (
      pkgs.lib.mapAttrsToList (version: compare "${name}/${version}") releases
    );
in
{
  inherit docs;
  docs-openapi = pkgs.runCommand "check-published-openapi" { } ''
    shopt -s globstar failglob
    ${pkgs.lib.concatStringsSep "\n" (pkgs.lib.mapAttrsToList checkPublished apis)}
    touch "$out"
  '';
  docs-examples = import ./examples.nix {
    inherit pkgs services module;
  };
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
  docs-browser =
    pkgs.runCommand "check-api-browser"
      {
        SITE = docs;
        FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
        CHROMIUM = pkgs.lib.getExe pkgs.chromium;
        nativeBuildInputs = [ (pkgs.python3.withPackages (p: [ p.playwright ])) ];
      }
      ''
        export HOME="$TMPDIR"
        cp "$SITE"/assets/*.js .
        ${pkgs.nodejs}/bin/node --input-type=module < ${../docs/tests/changes.mjs}
        python ${../docs/tests/api.py}
        touch "$out"
      '';
}
