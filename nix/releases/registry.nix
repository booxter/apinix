{
  family,
  applications ? {
    ${family} = { };
  },
  discover,
  original ? true,
}:
let
  upstreamDirectory = name: "services/${family}/upstream/${name}";
  schemaDirectory = name: "services/${family}/schemas/${name}";
in
{
  releases =
    pkgs:
    builtins.mapAttrs (
      name: policy:
      let
        directory = ../../. + "/${schemaDirectory name}";
        select =
          packageVersion:
          (pkgs.callPackage ../../lib/versions.nix { }).select (
            policy
            // {
              inherit directory packageVersion;
            }
          );
      in
      select pkgs.${name}.version
      // {
        inherit directory family select;
      }
    ) applications;

  schemas =
    pkgs: discoveryPkgs:
    builtins.mapAttrs (
      name: _:
      let
        packageVersion = pkgs.${name}.version;
        upstream = {
          openapi = original;
          directory = upstreamDirectory name;
          capture = servicePkgs: discover discoveryPkgs servicePkgs name;
          package = upstream.capture discoveryPkgs;
        };
        sourceDirectory = ../../. + "/${upstream.directory}";
        tools = [ (pkgs.callPackage ../../python { selectedFamily = family; }).schema ];
        openapi =
          version: source:
          pkgs.runCommand "${name}-openapi-${version}" { nativeBuildInputs = tools; } ''
            apinix-schema ${family} "${source}/${version}" --discover --service ${name} --output "$out"
          '';
        translate =
          version: source:
          pkgs.runCommand "${name}-settings-${version}" { nativeBuildInputs = tools; } ''
            apinix-schema ${family} ${openapi version source} --release ${version} --output "$out/${version}"
          '';
      in
      {
        inherit
          name
          packageVersion
          upstream
          translate
          ;
        inherit family;
        versions = (import ../../lib/versions.nix { inherit (pkgs) lib; }).list sourceDirectory;
        directory = schemaDirectory name;
        package = translate packageVersion sourceDirectory;
        openapi = version: openapi version sourceDirectory;
      }
    ) applications;
}
