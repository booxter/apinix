{ pkgs, module }:
name:
{ apiVersion, schemaFile }:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  key = "apinix-${name}-test-key";
  port = 8787;

  sections = import ./fixtures.nix { inherit (pkgs) lib; } name schema;
  root = "/srv/apinix";
  quality = if name == "lidarr" then "MP3-320" else "Bluray-720p";
  choice = name: [
    {
      inherit name;
      allowed = true;
    }
  ];
  cutoff = if name == "lidarr" then "Lossless" else quality;
  providers = import ./providers.nix {
    inherit (pkgs) lib;
    inherit name schema root;
  };
  resources =
    providers
    // {
      tag = {
        apinix-test = { };
        retained = { };
      };
    }
    // pkgs.lib.optionalAttrs (schema.resources ? rootfolder) {
      qualitydefinition.${quality}.title = "Apinix";
      customformat.Preferred.specifications.Title = {
        implementation = "ReleaseTitleSpecification";
        fields.value = "apinix";
      };
      qualityprofile.Apinix = {
        scores.Preferred = 42;
        inherit cutoff;
        items = choice cutoff;
      };
      rootfolder.${root} = pkgs.lib.optionalAttrs schema.resources.rootfolder.update {
        name = "Music";
        defaultMetadataProfile = "Apinix";
        defaultQualityProfile = "Apinix";
      };
    }
    // pkgs.lib.optionalAttrs (schema.resources ? metadataprofile) {
      metadataprofile.Apinix = {
        primaryAlbumTypes = choice "Album";
        secondaryAlbumTypes = choice "Studio";
        releaseStatuses = choice "Official";
      };
    };
in
assert builtins.attrNames resources == builtins.attrNames schema.resources;
pkgs.testers.runNixOSTest {
  name = "apinix-${name}-v${toString apiVersion}";
  containers.machine = {
    imports = [ module ];
    systemd.tmpfiles.rules = [
      "C /run/apinix-password 0600 root root - /etc/machine-id"
    ]
    ++ pkgs.lib.optional (resources ? rootfolder) "d ${root} 0755 ${name} - -";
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
      urls = builtins.mapAttrs (
        _: section: "http://127.0.0.1:${toString port}${section.path}"
      ) schema.sections;
    };
  };
  testScript = builtins.readFile ./test.py;
}
