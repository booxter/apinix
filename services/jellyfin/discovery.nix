{
  callPackage,
  dotnetCorePackages,
  jellyfin,
  runCommand,
}:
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
    server=${jellyfin}/lib/jellyfin
    cp -r ${./discovery} discovery
    chmod -R u+w discovery
    dotnet build discovery -p:JellyfinDir="$server" -o build
    dotnet build/Stores.dll "$server" stores.json
    apinix-discovery --executable ${jellyfin}/bin/jellyfin \
      --output "$out/${jellyfin.version}" jellyfin stores.json
  ''
