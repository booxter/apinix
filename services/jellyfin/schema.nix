{
  callPackage,
  jellyfin,
  runCommand,
}:
runCommand "jellyfin-settings-${jellyfin.version}"
  {
    nativeBuildInputs = [ (callPackage ../../schema { }) ];
  }
  ''
    export HOME="$TMPDIR"
    apinix-schema --executable ${jellyfin}/bin/jellyfin \
      --version ${jellyfin.version} --output "$out/${jellyfin.version}" jellyfin
  ''
