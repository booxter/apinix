name:
{
  untestedApis ? [ ],
}:
{ config, ... }:
{
  imports = [
    (import ../../lib/service.nix {
      inherit name untestedApis;
      versioned = true;
      adapter = "servarr";
      directory = ./schemas + "/${name}";
      url = "http://127.0.0.1:${toString config.services.${name}.settings.server.port}";
    })
  ];
}
