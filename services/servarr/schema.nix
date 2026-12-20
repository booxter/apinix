{
  pkgs,
  lib,
  callPackage,
  runCommand,
}:
name:
let
  package = pkgs.${name};
  application = lib.strings.toSentenceCase name;
  extractor = (callPackage ../../python { }).schema;
  swagger =
    lib.findSingle (dep: dep.pname == "Swashbuckle.AspNetCore.SwaggerGen")
      (throw "Missing SwaggerGen dependency for ${name}")
      (throw "Multiple SwaggerGen versions for ${name}")
      package.nugetDeps;
  cli = callPackage ./discovery/swagger-cli.nix { } swagger.version;
in
runCommand "${name}-settings-${package.version}"
  {
    nativeBuildInputs = [
      extractor
      cli
    ];
  }
  ''
    export HOME="$TMPDIR"
    assembly=$(find ${package}/lib -name '${application}.dll')
    apinix-schema --executable ${package}/bin/${application} \
      --version ${package.version} --output "$out/${package.version}" servarr "$assembly"
  ''
