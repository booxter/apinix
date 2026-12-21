{ lib, jellyfin }:
let
  swagger =
    lib.findSingle (input: input.pname or "" == "Swashbuckle.AspNetCore.SwaggerGen")
      (throw "Missing Jellyfin SwaggerGen dependency")
      (throw "Multiple Jellyfin SwaggerGen dependencies")
      jellyfin.buildInputs;

  inherit (swagger) version;
  fix = ./. + "/${version}";
in
if lib.versionAtLeast version "10.3.0" then
  { server = jellyfin; }
else if builtins.pathExists (fix + "/default.nix") then
  {
    server = import fix jellyfin;
    compatibility.swaggergen = version;
  }
else
  throw "Review XML comment ordering for Jellyfin SwaggerGen ${version}"
