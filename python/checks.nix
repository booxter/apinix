{
  pkgs,
  services,
  python ? pkgs.callPackage ./. { },
}:
let
  inherit (pkgs) lib;
  checkEnvironment =
    component: selected: expected:
    let
      cli = selected.${component};
      closure = pkgs.closureInfo { rootPaths = [ cli ]; };
      excluded = builtins.removeAttrs python.familyPackages expected;
    in
    ''
      ${lib.getExe cli} --help
      ${lib.getExe' selected.components.${component}.environment "python"} ${./tests/environment.py} \
        ${cli}/bin ${component} ${lib.escapeShellArgs expected}
      ${lib.concatMapStringsSep "\n" (package: ''
        if grep -Fx "${package}" ${closure}/store-paths; then
          echo "Unexpected family package in ${cli}" >&2
          exit 1
        fi
      '') (builtins.attrValues excluded)}
    '';
  checkComponent =
    component:
    { familyNames, ... }:
    checkEnvironment component python familyNames
    + lib.concatMapStringsSep "\n" (
      selectedFamily:
      checkEnvironment component (pkgs.callPackage ./. { inherit selectedFamily; }) [ selectedFamily ]
    ) familyNames;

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
        ++ lib.optional (component == "runtime") ./tests/test_standalone.py
        ++ lib.optional (component == "schema") ./tests/test_artifacts.py
        ++ lib.optionals (component != "runtime") (artifacts component)
        ++ map (
          name: services.${name}.python.root + "/tests/${component}"
        ) python.components.${component}.familyNames
      );
    };

  # Measure the engine together with its family packages, including shared policy.
  coverage =
    component:
    let
      sources = lib.concatStringsSep "," python.components.${component}.coverageModules;
      suite = tests component;
      others = lib.remove component (builtins.attrNames python.components);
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
        export PYTHONPATH="${./testing/src}:$PYTHONPATH"
        coverage run --source=${sources} --omit='${omit}' \
          -m pytest -p no:cacheprovider --import-mode=importlib --rootdir=${suite} ${suite}
        coverage report --fail-under=85
        touch "$out"
      '';
in
{
  python-environments = pkgs.runCommand "check-apinix-environments" { } ''
    ${lib.concatStringsSep "\n" (lib.mapAttrsToList checkComponent python.components)}
    touch "$out"
  '';
  runtime-coverage = coverage "runtime";
  schema-coverage = coverage "schema";
  discovery-coverage = coverage "discovery";
}
