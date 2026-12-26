{
  servicePkgs,
  lib,
  callPackage,
  dotnetCorePackages,
  runCommand,
}:
name:
let
  package = servicePkgs.${name};
  application = lib.strings.toSentenceCase name;
  extractor = (callPackage ../../python { selectedFamily = "servarr"; }).discovery;
  swagger =
    lib.findSingle (dep: dep.pname == "Swashbuckle.AspNetCore.SwaggerGen")
      (throw "Missing SwaggerGen dependency for ${name}")
      (throw "Multiple SwaggerGen versions for ${name}")
      package.nugetDeps;
  cli = callPackage ./discovery/swagger-cli.nix { } swagger.version;
in
runCommand "${name}-upstream-${package.version}"
  {
    passthru.compatibility.swagger-cli = swagger.version;
    # Swagger loads the assembly directly, bypassing the server wrapper.
    LD_LIBRARY_PATH = lib.makeLibraryPath package.dotnetRuntimeDeps;
    nativeBuildInputs = [
      extractor
      cli
    ];
  }
  ''
    export HOME="$TMPDIR"
    assembly=$(find ${package}/lib -name '${application}.dll')
    ${dotnetCorePackages.sdk_10_0}/bin/dotnet fsi --exec ${./discovery/choices.fsx} "$assembly" choices.json
    apinix-discovery --executable ${lib.getExe package} \
      --output "$out/${package.version}" servarr "$assembly"
    for api in "$out/${package.version}"/v*; do
      cp choices.json "$api/"
    done
  ''
