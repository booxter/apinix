{ pkgs }:
schema:
let
  release =
    packageVersion:
    let
      source = ../../. + "/${schema.upstream.directory}/${packageVersion}";
    in
    {
      inherit source packageVersion;
      original = schema.upstream.openapi;
      package = schema.openapi packageVersion;
    };
  releases = pkgs.lib.genAttrs schema.versions release;
in
{
  inherit releases;
  latest = releases.${pkgs.lib.last schema.versions};
}
