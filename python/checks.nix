{ pkgs, services }:
let
  inherit (pkgs) lib;
  python = pkgs.callPackage ./. { };
  families = builtins.attrNames services;
  artifacts =
    component:
    lib.concatMap (
      name:
      let
        root = ../services + "/${name}";
      in
      [ (root + "/upstream") ]
      ++ lib.optional (component == "schema") (root + "/schemas")
      ++ lib.optional (component == "discovery") (
        lib.fileset.maybeMissing (root + "/tests/test_upstream.py")
      )
    ) families;
  tests =
    component:
    lib.fileset.toSource {
      root = ../.;
      fileset = lib.fileset.unions (
        [ (./. + "/${component}/tests") ]
        ++ lib.optionals (component == "schema") [
          ./tests/test_artifacts.py
          ../lib/tests/validation.json
        ]
        ++ lib.optionals (component != "runtime") (artifacts component)
        ++ map (name: services.${name}.python.root + "/tests/${component}") python.adapterNames.${component}
      );
    };

  # Measure the engine together with its adapters, including shared policy.
  coverage =
    component:
    let
      sources = lib.concatStringsSep "," python.coverageModules.${component};
      suite = tests component;
      others = lib.remove component (builtins.attrNames python.environments);
      omit = lib.concatMapStringsSep "," (other: "*/apinix_*/${other}/*,*/apinix_*/${other}.py") others;
    in
    pkgs.runCommand "apinix-${component}-coverage"
      (
        python.checkEnv
        // {
          __darwinAllowLocalNetworking = true;
          nativeBuildInputs = [
            python.development
            pkgs.cacert
          ];
        }
      )
      ''
        coverage run --source=${sources} --omit='${omit}' \
          -m pytest -p no:cacheprovider --import-mode=importlib --rootdir=${suite} ${suite}
        coverage report --fail-under=85
        touch "$out"
      '';
in
{
  python-environments = pkgs.runCommand "check-apinix-environments" { } ''
    ${lib.concatMapStringsSep "\n"
      (component: ''
        ${lib.getExe python.${component}} --help
        ${python.environments.${component}}/bin/python ${./tests/environment.py} \
          ${component} ${lib.escapeShellArgs python.adapterNames.${component}}
      '')
      [
        "runtime"
        "schema"
        "discovery"
      ]
    }
    touch "$out"
  '';
  runtime-coverage = coverage "runtime";
  schema-coverage = coverage "schema";
  discovery-coverage = coverage "discovery";
}
