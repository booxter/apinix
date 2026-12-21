{
  callPackage,
  lib,
  dotnetCorePackages,
  jellyfin,
  runCommand,
}:
let
  selection = import ./compatibility { inherit lib jellyfin; };
in
runCommand "jellyfin-upstream-${jellyfin.version}"
  {
    passthru.compatibility = selection.compatibility or { };
    nativeBuildInputs = [
      dotnetCorePackages.sdk_10_0
      (callPackage ../../python { adapterFamily = "jellyfin"; }).discovery
    ];
  }
  ''
    export HOME="$TMPDIR"
    export DOTNET_CLI_TELEMETRY_OPTOUT=1
    server=${selection.server}/lib/jellyfin
    cp -r ${./discovery} discovery
    chmod -R u+w discovery
    dotnet build discovery -p:JellyfinDir="$server" -o build
    dotnet build/Stores.dll "$server" stores.json
    apinix-discovery --executable ${selection.server}/bin/jellyfin \
      --output "$out/${jellyfin.version}" jellyfin stores.json
  ''
