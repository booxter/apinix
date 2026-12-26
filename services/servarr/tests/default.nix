{ pkgs, module }:
name:
{ apiVersion, schemaFile }:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  key = "apinix-${name}-test-key";
  port = 8787;

  root = "/srv/apinix";
  applications = import ./fixtures/applications.nix;
  fixtures = {
    inherit (pkgs) lib;
    inherit name schema;
    application = applications.${name} or { };
  };
  sections = import ./fixtures/settings.nix fixtures;
  resourceFixtures = fixtures // {
    inherit root;
    supported = resource: builtins.intersectAttrs schema.resources.${resource}.settings.properties;
  };
  providers = import ./fixtures/providers.nix resourceFixtures;
  resources = providers // import ./fixtures/resources.nix resourceFixtures;
in
assert builtins.attrNames resources == builtins.attrNames schema.resources;
pkgs.testers.runNixOSTest {
  name = "apinix-${name}-v${toString apiVersion}";
  containers.machine = {
    imports = [ module ];
    systemd.tmpfiles.rules = [
      "C /run/apinix-password 0600 root root - /etc/machine-id"
    ]
    ++ pkgs.lib.optional (
      resources ? rootfolder || resources ? remotepathmapping
    ) "d ${root} 0755 ${name} - -";
    services.${name} = {
      enable = true;
      settings.auth.apiKey = key;
      settings.server.port = port;

      apinix = {
        inherit apiVersion;
        enable = true;
        apiKeyFile = toString (pkgs.writeText "test-api-key" key);
        settings = builtins.mapAttrs (_: test: test.managed) sections;
        inherit resources;
      };
    };
    environment.etc."test.json".text = builtins.toJSON {
      inherit
        name
        key
        sections
        resources
        ;
      collections = builtins.mapAttrs (
        _: resource: "http://127.0.0.1:${toString port}${resource.path}"
      ) schema.resources;
      providers = builtins.attrNames providers;
      fieldsByImplementation = builtins.mapAttrs (_: spec: spec.fieldsByImplementation) (
        pkgs.lib.filterAttrs (_: spec: spec ? fieldsByImplementation) schema.resources
      );
      references = builtins.mapAttrs (_: resource: resource.references or { }) schema.resources;
      identities = builtins.mapAttrs (_: resource: resource.identity) schema.resources;
      urls = builtins.mapAttrs (
        _: section: "http://127.0.0.1:${toString port}${section.path}"
      ) schema.sections;
    };
  };
  testScript = builtins.readFile ./test.py;
}
