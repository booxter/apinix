{
  callPackage,
  lib,
  dotnetCorePackages,
  jellyfin,
  runCommand,
}:
let
  # Backport Swashbuckle #4129 until Jellyfin ships 10.3.0. With older
  # versions XML file order decides whether a type hides a property summary.
  swashbuckleVersion = "10.3.0";
  swashbuckle = {
    "Swashbuckle.AspNetCore" = "sha256-fI8yKhEuoLRJtQ2imBCgLujzrLRinshYmQu+FAra7BU=";
    "Swashbuckle.AspNetCore.ReDoc" = "sha256-kUggyyCOx373FqWyneuXH57uvbbdxsKIAfk6PHXzm/k=";
    "Swashbuckle.AspNetCore.Swagger" = "sha256-9N1a0Bawa4BmcpoOXfs67yvSPnlSyyJOBjiH80Fy5zg=";
    "Swashbuckle.AspNetCore.SwaggerGen" = "sha256-rMUQQuuIWpsf0aW97FA4Pg7ILDbHtE2E1Y3h9/4J8Os=";
    "Swashbuckle.AspNetCore.SwaggerUI" = "sha256-+ulNdMXoRT4tolOqD+uokroWVteH2HHtRDqzZyOo3N0=";
  };
  upgrade =
    input:
    if swashbuckle ? ${input.pname or ""} then
      input.override {
        version = swashbuckleVersion;
        hash = swashbuckle.${input.pname};
      }
    else
      input;

  swagger =
    lib.findSingle (input: input.pname or "" == "Swashbuckle.AspNetCore.SwaggerGen")
      (throw "Missing Jellyfin SwaggerGen dependency")
      (throw "Multiple Jellyfin SwaggerGen dependencies")
      jellyfin.buildInputs;

  discoveryServer =
    if lib.versionAtLeast swagger.version swashbuckleVersion then
      jellyfin
    else if swagger.version == "6.2.3" then
      jellyfin.overrideAttrs (old: {
        patches = (old.patches or [ ]) ++ [ ./discovery/merge-xml-comments.patch ];
      })
    else if swagger.version == "10.2.3" then
      jellyfin.overrideAttrs (old: {
        buildInputs = map upgrade old.buildInputs;
        postPatch = (old.postPatch or "") + ''
          substituteInPlace Directory.Packages.props \
            --replace-fail 'Swashbuckle.AspNetCore" Version="10.2.3"' 'Swashbuckle.AspNetCore" Version="${swashbuckleVersion}"' \
            --replace-fail 'Swashbuckle.AspNetCore.ReDoc" Version="10.2.3"' 'Swashbuckle.AspNetCore.ReDoc" Version="${swashbuckleVersion}"'
        '';
      })
    else
      throw "Review XML comment ordering for Jellyfin SwaggerGen ${swagger.version}";
in
runCommand "jellyfin-upstream-${jellyfin.version}"
  {
    nativeBuildInputs = [
      dotnetCorePackages.sdk_10_0
      (callPackage ../../python { }).discovery
    ];
  }
  ''
    export HOME="$TMPDIR"
    export DOTNET_CLI_TELEMETRY_OPTOUT=1
    server=${discoveryServer}/lib/jellyfin
    cp -r ${./discovery} discovery
    chmod -R u+w discovery
    dotnet build discovery -p:JellyfinDir="$server" -o build
    dotnet build/Stores.dll "$server" stores.json
    apinix-discovery --executable ${discoveryServer}/bin/jellyfin \
      --output "$out/${jellyfin.version}" jellyfin stores.json
  ''
