{
  schemas = pkgs: discoveryPkgs: {
    aurral.upstream = {
      directory = "services/aurral/upstream/aurral";
      package = discoveryPkgs.callPackage ./discovery.nix { };
      openapi = false;
    };
    aurral.openapi =
      source:
      let
        python = pkgs.callPackage ../../python { };
        adapter = python.build {
          root = ./python;
          checkEnv.AURRAL_UPSTREAM = "${./upstream/aurral}";
        };
      in
      pkgs.runCommand "aurral-openapi" { } ''
        mkdir "$out"
        PYTHONPATH=${adapter}/${pkgs.python3.sitePackages} \
          ${python.environments.schema}/bin/python -c 'from apinix_aurral.schema.openapi import main; main()' ${source} "$out/openapi.json"
      '';
  };
}
