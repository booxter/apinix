{ lib, runCommand }:
let
  evaluateOption = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  selector =
    second:
    (lib.evalModules {
      modules = [
        {
          options.settings = option {
            properties.language.selectOptions = [
              {
                name = "English";
                value = 1;
              }
              {
                name = "Ukrainian";
                value = 32;
              }
            ];
          };
        }
        { settings.language = "Ukrainian"; }
        { settings.language = second; }
      ];
    }).config.settings.language;
  merged =
    second:
    (lib.evalModules {
      modules = [
        {
          options.settings = option {
            properties.labels = {
              type = "array";
              items.type = "string";
              uniqueItems = true;
            };
            properties.account = {
              type = "object";
              required = [
                "name"
                "enabled"
              ];
              properties = {
                name.type = "string";
                enabled.type = "boolean";
              };
            };
          };
        }
        {
          settings.account.name = "reader";
          settings.labels = [ "first" ];
        }
        {
          settings.account.enabled = false;
          settings.labels = [ second ];
        }
      ];
    }).config.settings;

  nested = evaluateOption (option {
    properties.items = {
      type = "array";
      uniqueItems = true;
      items = {
        type = "object";
        required = [ "allowed" ];
        properties = {
          name.type = "string";
          allowed.type = "boolean";
        };
      };
    };
  });

  evaluate = evaluateOption (option {
    properties = {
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
  });
  rejects = result: !(builtins.tryEval (builtins.deepSeq result true)).success;
  declared = {
    enabled = false;
    path = "";
    count = 0;
  };
in
assert selector 32 == 32;
assert rejects (selector 1);
assert
  (merged "second").account == {
    name = "reader";
    enabled = false;
  };
assert rejects (merged "first");
assert rejects (nested {
  items = [ { allowed = null; } ];
});
assert rejects (nested {
  items = [
    { allowed = true; }
    {
      allowed = true;
      name = null;
    }
  ];
});
assert evaluate (declared // { mode = null; }) == declared;
assert rejects (evaluate {
  count = 2147483648;
});
runCommand "check-settings-options" { } "touch $out"
