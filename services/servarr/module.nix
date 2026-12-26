service:
{
  untestedApis ? [ ],
}:
{ config, ... }:
{
  imports = [
    (import ../../lib/module.nix {
      inherit service untestedApis;
      hasApiVersions = true;
      family = "servarr";
      schemaDir = ./schemas + "/${service}";
      url = "http://127.0.0.1:${toString config.services.${service}.settings.server.port}";
    })
  ];
}
