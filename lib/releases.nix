{
  family,
  applications,
  discover,
}:
let
  directory = name: "services/${family}/schemas/${name}";
in
{
  releases =
    pkgs:
    builtins.mapAttrs (
      name: policy:
      pkgs.callPackage ./versions.nix { } (
        policy
        // {
          directory = ../. + "/${directory name}";
          packageVersion = pkgs.${name}.version;
        }
      )
    ) applications;

  schemas =
    pkgs: discoveryPkgs:
    builtins.mapAttrs (
      name: _:
      let
        version = pkgs.${name}.version;
        upstream = {
          directory = "services/${family}/upstream/${name}";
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
