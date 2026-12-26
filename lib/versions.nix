{ lib }:
let
  list =
    directory:
    lib.sort lib.versionOlder (
      builtins.attrNames (lib.filterAttrs (_: kind: kind == "directory") (builtins.readDir directory))
    );
in
{
  inherit list;
  select =
    {
      directory,
      packageVersion,
      strictVersions ? true,
      untestedApis ? [ ],
    }:
    let
      name = baseNameOf directory;
      packageVersions = list directory;
      olderVersions = builtins.filter (version: lib.versionOlder version packageVersion) packageVersions;
      schemaVersion =
        if builtins.elem packageVersion packageVersions then
          packageVersion
        else if !strictVersions && olderVersions != [ ] then
          lib.last olderVersions
        else
          throw "Apinix has no schema for ${name} ${packageVersion}. Supported packages: ${lib.concatStringsSep ", " packageVersions}. Set services.${name}.package to a supported release.";
      schemaDir = directory + "/${schemaVersion}";
      files = builtins.attrNames (builtins.readDir schemaDir);

      parseApiVersion =
        file:
        let
          match = builtins.match "v([0-9]+)\\.json" file;
        in
        lib.optional (match != null) (lib.toInt (builtins.head match));
      apiVersions = lib.sort builtins.lessThan (lib.concatMap parseApiVersion files);
      availableApis =
        if !(builtins.elem "schema.json" files) then
          apiVersions
        else if apiVersions == [ ] then
          [ null ]
        else
          throw "Mixed versioned and unversioned schemas for ${name} ${schemaVersion}.";
      testedApis = lib.subtractLists untestedApis availableApis;
    in
    {
      inherit
        availableApis
        testedApis
        packageVersion
        schemaVersion
        ;
      defaultApi =
        if testedApis == [ ] then
          throw "No tested API for ${name} ${schemaVersion}. Set services.${name}.apinix.apiVersion explicitly."
        else
          lib.last testedApis;
      schemaFile =
        version:
        if builtins.elem version availableApis then
          schemaDir + (if version == null then "/schema.json" else "/v${toString version}.json")
        else
          throw "No API v${toString version} for ${name} ${schemaVersion}. Available versions: ${
            lib.concatMapStringsSep ", " toString availableApis
          }.";
    };
}
