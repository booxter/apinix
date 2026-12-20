{
  servicePkgs,
  lib,
  callPackage,
  runCommand,
}:
name:
let
  package = servicePkgs.${name};
  application = lib.strings.toSentenceCase name;
  extractor = (callPackage ../../python { }).discovery;
  swagger =
    lib.findSingle (dep: dep.pname == "Swashbuckle.AspNetCore.SwaggerGen")
      (throw "Missing SwaggerGen dependency for ${name}")
      (throw "Multiple SwaggerGen versions for ${name}")
      package.nugetDeps;
  cli = callPackage ./discovery/swagger-cli.nix { } swagger.version;
in
runCommand "${name}-upstream-${package.version}"
  {
    nativeBuildInputs = [
      extractor
      cli
    ];
  }
  ''
    export HOME="$TMPDIR"
    assembly=$(find ${package}/lib -name '${application}.dll')
    apinix-discovery --executable ${package}/bin/${application} \
      --output "$out/${package.version}" servarr "$assembly"
  ''
