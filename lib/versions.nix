{ lib }:
{
  directory,
  packageVersion,
  strict ? true,
  untested ? [ ],
}:
let
  name = baseNameOf directory;
  releases = import ./package-versions.nix { inherit lib; } directory;
  older = builtins.filter (version: lib.versionOlder version packageVersion) releases;
  schemaVersion =
    if builtins.elem packageVersion releases then
      packageVersion
    else if !strict && older != [ ] then
      lib.last older
    else
      throw "Apinix has no schema for ${name} ${packageVersion}. Supported packages: ${lib.concatStringsSep ", " releases}. Set services.${name}.package to a supported release.";
  release = directory + "/${schemaVersion}";
  files = builtins.attrNames (builtins.readDir release);

  versionOf =
    file:
    let
      match = builtins.match "v([0-9]+)\\.json" file;
    in
    lib.optional (match != null) (lib.toInt (builtins.head match));
  numbered = lib.sort builtins.lessThan (lib.concatMap versionOf files);
  available =
    if !(builtins.elem "schema.json" files) then
      numbered
    else if numbered == [ ] then
      [ null ]
    else
      throw "Mixed versioned and unversioned schemas for ${name} ${schemaVersion}.";
  tested = lib.subtractLists untested available;
in
{
  inherit
    available
    tested
    packageVersion
    schemaVersion
    ;
  default =
    if tested == [ ] then
      throw "No tested API for ${name} ${schemaVersion}. Set services.${name}.apinix.apiVersion explicitly."
    else
      lib.last tested;
  schemaFile =
    version:
    if builtins.elem version available then
      release + (if version == null then "/schema.json" else "/v${toString version}.json")
    else
      throw "No API v${toString version} for ${name} ${schemaVersion}. Available versions: ${
        lib.concatMapStringsSep ", " toString available
      }.";
}
