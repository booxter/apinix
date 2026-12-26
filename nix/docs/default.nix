{
  pkgs,
  services,
  module,
  apis,
}:
let
  site = import ./pages.nix {
    inherit
      pkgs
      module
      services
      apis
      ;
  };
  files = builtins.mapAttrs (path: text: pkgs.writeText (baseNameOf path) text) site.pages;
  matching = suffix: pkgs.lib.filterAttrs (path: _: pkgs.lib.hasSuffix suffix path) files;
  generated = pkgs.linkFarm "apinix-reference" (matching ".md" // site.specs);
  inventories = pkgs.linkFarm "apinix-inventories" (matching ".json");
  specs = pkgs.linkFarm "apinix-openapi" site.specs;
  registry = pkgs.writeText "releases.json" (builtins.toJSON site.registry);
  availability = pkgs.runCommand "apinix-availability" { } ''
    cp -RL ${inventories} "$out"
    chmod -R u+w "$out"
    cp ${../../docs/assets/operations.js} operations.js
    ${pkgs.nodejs}/bin/node --input-type=module - "$out" ${specs} ${registry} < ${./availability.mjs}
  '';
  runtime = (pkgs.callPackage ../../python { }).components.runtime.environment;
  declarations = pkgs.writeText "declarations.json" (builtins.toJSON site.declarations);
  scalar = pkgs.callPackage ../pkgs/scalar.nix { };
  python = pkgs.python3.withPackages (p: [
    p.lxml
    p.mkdocs
    p.mkdocs-material
  ]);
  config = pkgs.writeText "mkdocs.yml" (
    builtins.toJSON {
      INHERIT = "base.yml";
      nav = [
        { Home = "index.md"; }
        { "NixOS" = "getting-started.md"; }
        { "Standalone CLI" = "standalone.md"; }
        {
          Guides = [
            { "Preview and apply" = "guides/changes.md"; }
            { "Match entries" = "guides/resources.md"; }
            { "Choose a package and API" = "guides/versions.md"; }
            { "Keep keys private" = "guides/secrets.md"; }
          ];
        }
        { Services = site.navigation; }
        { Contributing = "contributing.md"; }
      ];
    }
  );
in
{
  inherit availability;
  docs = pkgs.runCommand "apinix-docs" { nativeBuildInputs = [ python ]; } ''
    cp -RL ${generated} docs
    chmod -R u+w docs
    cp -R ${availability}/. docs/
    chmod -R u+w docs
    cp ${../../docs}/mkdocs.yml base.yml
    cp -R ${../../docs}/overrides overrides
    cp ${config} mkdocs.yml
    cp -R ${../../docs}/assets docs/
    chmod u+w docs/assets
    cp -R ${scalar} docs/assets/scalar
    cp ${../../docs}/getting-started.md ${../../docs}/standalone.md docs/
    cp ${../../CONTRIBUTING.md} docs/contributing.md
    cp -R ${../../docs}/guides docs/
    ln -s ${../../docs}/snippets snippets
    ln -s ${
      pkgs.linkFarm "apinix-examples" (
        builtins.mapAttrs (_: service: service.docs + "/examples") services
      )
    } examples
    ${pkgs.lib.getExe' runtime "python"} ${./declarations.py} ${declarations}
    mkdocs build --strict --site-dir "$out"
    python ${./tests/availability.py} "$out"
    python ${./tests/cli_reference.py} ${declarations} "$out"
  '';
}
