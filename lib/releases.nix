{
  family,
  applications,
  discover,
}:
let
  upstreamDirectory = name: "services/${family}/upstream/${name}";
  directory = name: "services/${family}/schemas/${name}";
in
{
  releases =
    pkgs:
    builtins.mapAttrs (
      name: policy:
      let
        packageVersion = pkgs.${name}.version;
        release = pkgs.callPackage ./versions.nix { } (
          policy
          // {
            directory = ../. + "/${directory name}";
            inherit packageVersion;
          }
        );
      in
      release
      // {
        inherit family;
        openapiFile =
          version:
          ../.
          + "/${upstreamDirectory name}/${packageVersion}"
          + pkgs.lib.optionalString (version != null) "/v${toString version}"
          + "/openapi.json";
      }
    ) applications;

  schemas =
    pkgs: discoveryPkgs:
    builtins.mapAttrs (
      name: _:
      let
        version = pkgs.${name}.version;
        upstream = {
          directory = upstreamDirectory name;
          package = discover discoveryPkgs name;
        };
        translate =
          source:
          pkgs.runCommand "${name}-settings-${version}"
            {
              nativeBuildInputs = [ (pkgs.callPackage ../python { }).schema ];
            }
            ''
              apinix-schema ${family} "${source}/${version}" --output "$out/${version}"
            '';
      in
      {
        inherit upstream translate;
        directory = directory name;
        package = translate (../. + "/${upstream.directory}");
      }
    ) applications;
}
