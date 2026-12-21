{
  family,
  applications,
  discover,
  enrich ? false,
  original ? true,
  implementations ? [ ],
}:
let
  pins = builtins.fromJSON (builtins.readFile ../nix/releases.json);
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
  directory = name: "services/${family}/schemas/${name}";
in
{
  inherit implementations;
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
        tools = [ (pkgs.callPackage ../python { }).schema ];
        openapi = version: source:
          pkgs.runCommand "${name}-openapi-${version}" { nativeBuildInputs = tools; } ''
            apinix-schema ${family} "${source}/${version}" --discover --output "$out"
          '';
        translate =
          version: source:
          let
            selector =
              if implementations == [ ] then
                ""
              else if pkgs.lib.isDerivation source then
                ''--implementation "$(cat ${source}/implementation)"''
              else
                "--implementation ${pkgs.lib.escapeShellArg (implementation name version)}";
          in
          pkgs.runCommand "${name}-settings-${version}"
            {
              nativeBuildInputs = [ (pkgs.callPackage ../python { }).schema ];
            }
            ''
              ${if enrich then ''
                apinix-schema ${family} ${openapi version source} --release ${version} --output "$out/${version}"
              '' else ''
              apinix-schema ${family} "${source}/${version}" ${selector} --output "$out/${version}"
              ''}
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
        versions = import ./package-versions.nix { inherit (pkgs) lib; } (../. + "/${upstream.directory}");
        directory = directory name;
        package = translate packageVersion (../. + "/${upstream.directory}");
      } // pkgs.lib.optionalAttrs enrich {
        openapi = { packageVersion, ... }: openapi packageVersion (../. + "/${upstream.directory}");
      }
    ) applications;
}
