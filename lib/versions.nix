{ lib }:
{
  directory,
  packageVersion,
  untested ? [ ],
}:
let
  name = baseNameOf directory;
  release = directory + "/${packageVersion}";
  files =
    if builtins.pathExists release then
      builtins.attrNames (builtins.readDir release)
    else
      throw "Apinix has no schema for ${name} ${packageVersion}. Use a matching package or regenerate schemas.";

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
      throw "Mixed versioned and unversioned schemas for ${name} ${packageVersion}.";
  tested = lib.subtractLists untested available;
in
{
  inherit available tested;
  default =
    if tested == [ ] then
      throw "No tested API for ${name} ${packageVersion}. Set apinix.${name}.apiVersion explicitly."
    else
      lib.last tested;
  schemaFile =
    version:
    if builtins.elem version available then
      release + (if version == null then "/schema.json" else "/v${toString version}.json")
    else
      throw "No API v${toString version} for ${name} ${packageVersion}. Available versions: ${
        lib.concatMapStringsSep ", " toString available
      }.";
}
