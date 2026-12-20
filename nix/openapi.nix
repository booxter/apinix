{ pkgs }:
schema:
let
  release =
    packageVersion:
    let
      source = ../. + "/${schema.upstream.directory}/${packageVersion}";
    in
    {
      inherit source packageVersion;
      discovered = schema ? openapi;
      original = schema.upstream.openapi or true;
      package =
        if schema ? openapi then
          schema.openapi { inherit source packageVersion; }
        else
          pkgs.runCommand "${schema.name}-openapi-${packageVersion}" { } ''
            cd ${source}
            shopt -s globstar failglob
            mkdir -p "$out"
            cp --parents **/openapi.json "$out"
          '';
    };
  releases = pkgs.lib.genAttrs schema.versions release;
in
{
  inherit releases;
  current = releases.${schema.packageVersion};
}
