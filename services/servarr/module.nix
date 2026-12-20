name:
{
  untested ? [ ],
}:
{ config, ... }:
{
  imports = [
    (import ../../lib/service.nix {
      inherit name untested;
      versioned = true;
      adapter = "servarr";
      directory = ./schemas + "/${name}";
      url = "http://127.0.0.1:${toString config.services.${name}.settings.server.port}";
    })
  ];
}
