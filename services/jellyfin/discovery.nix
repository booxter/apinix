{
  callPackage,
  dotnetCorePackages,
  jellyfin,
  runCommand,
}:
let
  # Swagger applies overlapping type and property descriptions in XML file
  # order. Make discovery independent of the builder's directory order.
  discoveryServer = jellyfin.overrideAttrs (old: {
    patches = (old.patches or [ ]) ++ [ ./discovery/order-xml-comments.patch ];
  });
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
