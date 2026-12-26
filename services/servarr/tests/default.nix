{ pkgs, module }:
name:
{ apiVersion, schemaFile }:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  key = builtins.substring 0 32 (builtins.hashString "sha256" name);
  keyFile = pkgs.writeText "test-api-key" key;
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
  private = name == "prowlarr";
  indexer = providers.indexer.Apinix;
  resources =
    providers
    // import ./fixtures/resources.nix resourceFixtures
    // pkgs.lib.optionalAttrs private {
      indexer.HiddenTracker = removeAttrs indexer [ "secretFiles" ];
    };
  # Use a custom parent because the apps filter different standard categories.
  capabilities =
    id:
    pkgs.writeText "caps.xml" ''
      <caps>
        <searching><search available="yes" supportedParams="q"/></searching>
        <categories>
          <category id="100000" name="Archive">
            <subcat id="${toString id}" name="Local"/>
            <subcat id="100201" name="Shared"/>
          </category>
          <category id="100300" name="Recent">
            <subcat id="100301" name="Shared"/>
          </category>
        </categories>
      </caps>
    '';
  feeds = pkgs.linkFarm "indexer-fixtures" {
    "east/custom" = capabilities 100123;
    "west/custom" = capabilities 100456;
  };
  indexers = pkgs.writeText "test-indexers" (
    builtins.toJSON {
      HiddenTracker = pkgs.lib.recursiveUpdate resources.indexer.HiddenTracker {
        fields.apiKey = "first-test-credential";
      };
    }
  );
in
assert builtins.attrNames resources == builtins.attrNames schema.resources;
pkgs.testers.runNixOSTest {
  name = "apinix-${name}-v${toString apiVersion}";
  containers.machine = { apinixRuntimes, ... }: {
    imports = [ module ];
    environment.systemPackages = [ apinixRuntimes.servarr ];
    systemd.services.indexers = pkgs.lib.mkIf (!private) {
      wantedBy = [ "multi-user.target" ];
      serviceConfig.ExecStart = "${pkgs.python3}/bin/python -m http.server 8384 --bind 127.0.0.1 --directory ${feeds}";
    };
    systemd.tmpfiles.rules = [
      "C /run/apinix-password 0600 root root - /etc/machine-id"
    ]
    ++ pkgs.lib.optional private "C /run/indexers 0600 root root - ${indexers}"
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
        apiKeyFile = toString keyFile;
        settings = builtins.mapAttrs (_: test: test.managed) sections;
        resources = removeAttrs resources (pkgs.lib.optional private "indexer");
        resourceFiles = pkgs.lib.optionalAttrs private {
          indexer = {
            path = "/run/indexers";
            format = "json";
          };
        };
      };
    };
    environment.etc."test.json".text = builtins.toJSON {
      keyFile = toString keyFile;
      standalone = pkgs.lib.concatStringsSep " " [
        "apinix apply ${name} --strict --package-version ${schema.version}"
        "--api-version ${toString apiVersion} --url http://127.0.0.1:${toString port}"
        "--api-key-file ${keyFile} --state-dir /run/standalone --config /run/choice.json"
      ];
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
