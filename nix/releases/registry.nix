{
  family,
  applications ? {
    ${family} = { };
  },
  discover,
  original ? true,
  implementations ? [ ],
}:
let
  pins = builtins.fromJSON (builtins.readFile ../releases.json);
  implementation =
    name: version:
    let
      choice = pins.${name}.${version}.implementation or null;
    in
    if implementations == [ ] && choice == null then
      null
    else if builtins.elem choice implementations then
      choice
    else
      throw "Unknown or missing implementation for ${name} ${version}";
  upstreamDirectory = name: "services/${family}/upstream/${name}";
  schemaDirectory = name: "services/${family}/schemas/${name}";
in
{
  inherit implementations;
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
        implementation = implementation name pkgs.${name}.version;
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
            apinix-schema ${family} "${source}/${version}" --discover --output "$out"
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
        inherit implementations family;
        implementation = implementation name;
        versions = (import ../../lib/versions.nix { inherit (pkgs) lib; }).list sourceDirectory;
        directory = schemaDirectory name;
        package = translate packageVersion sourceDirectory;
        openapi = version: openapi version sourceDirectory;
      }
    ) applications;
}
