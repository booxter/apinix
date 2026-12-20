{
  callPackage,
  dotnetCorePackages,
  jellyfin,
  runCommand,
}:
runCommand "jellyfin-settings-${jellyfin.version}"
  {
    nativeBuildInputs = [
      dotnetCorePackages.sdk_10_0
      (callPackage ../../python/schema { })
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
    apinix-schema --executable ${jellyfin}/bin/jellyfin \
      --version ${jellyfin.version} --output "$out/${jellyfin.version}" jellyfin stores.json
  ''
