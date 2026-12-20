{ pkgs, module }:
name:
{ apiVersion, schemaFile }:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  key = "apinix-${name}-test-key";
  port = 8787;

  sections = import ./fixtures.nix { inherit (pkgs) lib; } name schema;
  resources.tag = {
    apinix-test = { };
    retained = { };
  };
in
assert builtins.attrNames resources == builtins.attrNames schema.resources;
pkgs.testers.runNixOSTest {
  name = "apinix-${name}-v${toString apiVersion}";
  containers.machine = {
    imports = [ module ];
    services.${name} = {
      enable = true;
      settings.auth.apiKey = key;
      settings.server.port = port;
    };
    apinix.${name} = {
      inherit apiVersion;
      enable = true;
      apiKeyFile = toString (pkgs.writeText "test-api-key" key);
      settings = builtins.mapAttrs (_: test: test.managed) sections;
      inherit resources;
    };
    environment.etc."test.json".text = builtins.toJSON {
      inherit name key sections;
      tagUrl = "http://127.0.0.1:${toString port}${schema.resources.tag.path}";
      urls = builtins.mapAttrs (
        _: section: "http://127.0.0.1:${toString port}${section.path}"
      ) schema.sections;
    };
  };
  testScript = builtins.readFile ./test.py;
}
