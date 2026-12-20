{
  lib,
  runCommand,
}:
let
  evaluateOption = import ./evaluate.nix { inherit lib; };
  evaluateSection = section: evaluateOption (import ../options.nix { inherit lib; } section.settings);
  evaluateLabels = evaluateOption (
    import ../collection-option.nix { inherit lib; } "labels" {
      identity = "label";
      pattern = "[a-z0-9-]+";
      settings.properties = { };
    }
  );
  nested = evaluateSection {
    settings.properties.items = {
      type = "array";
      items = {
        type = "object";
        properties = {
          name.type = "string";
          allowed.type = "boolean";
        };
      };
    };
  };
  evaluate = evaluateSection {
    settings.properties = {
      enabled.type = "boolean";
      path.type = "string";
      count = {
        type = "integer";
        format = "int32";
      };
      mode.enum = [
        "auto"
        "manual"
      ];
    };
  };
  rejects =
    evaluator: settings:
    let
      result = evaluator settings;
    in
    !(builtins.tryEval (builtins.deepSeq result true)).success;
  rejected = rejects evaluate;

  declared = {
    enabled = false;
    path = "";
    count = 0;
    mode = "auto";
  };
in
assert nested { items = [ { allowed = false; } ]; } == { items = [ { allowed = false; } ]; };
assert rejects nested { items = [ { allowed = "yes"; } ]; };
assert evaluateLabels { work-1 = { }; } == { work-1 = { }; };
assert rejects evaluateLabels { Mixed = { }; };
assert rejects evaluateLabels { work.label = "another"; };
assert evaluate { } == { };
assert evaluate declared == declared;
assert evaluate (declared // { mode = null; }) == builtins.removeAttrs declared [ "mode" ];
assert rejected { mode = "never"; };
assert rejected { enabled = 1; };
assert rejected { count = 2147483648; };
assert rejected { id = 1; };
runCommand "check-settings-options" { } "touch $out"
