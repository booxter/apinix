{ pkgs, ... }:
{
  services.jellyfin.apinix.resources.plugins.a629c0dafac54c7e931a7174223f14c8 = {
    configurationFile = toString (
      pkgs.writeText "audiodb.json" (
        builtins.toJSON {
          ReplaceAlbumName = false;
        }
      )
    );
  };
}
