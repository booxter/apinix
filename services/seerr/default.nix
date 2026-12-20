{
  schemas = pkgs: discoveryPkgs: {
    seerr = {
      upstream = {
        directory = "services/seerr/upstream/seerr";
        package = discoveryPkgs.callPackage ./discovery.nix { };
      };
      openapi =
        source:
        let
          python = pkgs.callPackage ../../python { };
          adapter = python.build {
            root = ./python;
            checkEnv.SEERR_UPSTREAM = "${source}";
          };
        in
        pkgs.runCommand "seerr-openapi" { nativeBuildInputs = [ adapter ]; } ''
          mkdir -p "$out"
          for api in ${source}/v*; do
            version=$(basename "$api")
            mkdir "$out/$version"
            apinix-seerr-openapi "$api" "$out/$version/openapi.json"
          done
        '';
    };
  };
}
