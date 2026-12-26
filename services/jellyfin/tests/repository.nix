{ pkgs, ... }:
let
  version = "0.5.3.0";
  archive = pkgs.fetchurl {
    url = "https://github.com/TheXaman/jellyfin-plugin-languageTags/releases/download/v${version}/language-tags_${version}.zip";
    hash = "sha256-FO2gSTDDMELSVSUs4XUN8x1H4sZsQkkV4GmbTdEZqgA=";
  };
  manifest = [
    {
      name = "Language Tags";
      guid = "e6ee25c2-d12c-4382-a48c-66ee9c1c33cb";
      versions = [
        {
          inherit version;
          targetAbi = "10.11.0.0";
          sourceUrl = "http://127.0.0.1:9001/plugin.zip";
          checksum = "8b6b11b949e5b4213f446843f2b9e651";
        }
      ];
    }
  ];
in
{
  environment.etc = {
    "repository/plugin.zip".source = archive;
    "repository/manifest.json".text = builtins.toJSON manifest;
  };
  systemd.services.plugin-repository = {
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      DynamicUser = true;
      WorkingDirectory = "/etc/repository";
      ExecStart = "${pkgs.python3}/bin/python -m http.server 9001 --bind 127.0.0.1";
    };
  };
}
