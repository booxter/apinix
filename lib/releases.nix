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
        select =
          packageVersion:
          pkgs.callPackage ./versions.nix { } (
            policy
            // {
              directory = ../. + "/${directory name}";
              inherit packageVersion;
            }
          );
      in
      select pkgs.${name}.version
      // {
        inherit family select;
      }
    ) applications;

  schemas =
    pkgs: discoveryPkgs:
    builtins.mapAttrs (
      name: _:
      let
        packageVersion = pkgs.${name}.version;
        upstream = {
          directory = upstreamDirectory name;
          capture = servicePkgs: discover discoveryPkgs servicePkgs name;
          package = upstream.capture discoveryPkgs;
        };
        translate =
          version: source:
          pkgs.runCommand "${name}-settings-${version}"
            {
              nativeBuildInputs = [ (pkgs.callPackage ../python { }).schema ];
            }
            ''
              apinix-schema ${family} "${source}/${version}" --output "$out/${version}"
            '';
      in
      {
        inherit
          name
          packageVersion
          upstream
          translate
          ;
        versions = import ./package-versions.nix { inherit (pkgs) lib; } (../. + "/${upstream.directory}");
        directory = directory name;
        package = translate packageVersion (../. + "/${upstream.directory}");
      }
    ) applications;
}
