{
  lib,
  runCommand,
}:
let
  evaluateOption = import ./evaluate.nix { inherit lib; };
  evaluateSection = section: evaluateOption (import ../options.nix { inherit lib; } section.settings);
  merged =
    second:
    (lib.evalModules {
      modules = [
        {
          options.settings = import ../options.nix { inherit lib; } {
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
  evaluateLabels = evaluateOption (
    import ../collection-option.nix { inherit lib; } "labels" {
      identity = "label";
      pattern = "[a-z0-9-]+";
      settings.properties = { };
    }
  );
  evaluateViews = evaluateSection {
    settings.properties.views = {
      type = "object";
      propertyNames = {
        pattern = "^[^/]+$";
        not.enum = [
          "."
          ".."
        ];
      };
      additionalProperties.type = "boolean";
    };
  };
  evaluateProvider = evaluateOption (
    import ../collection-option.nix { inherit lib; } "provider" {
      identity = "name";
      pattern = ".+";
      settings.properties = {
        implementation.type = "string";
        fields = {
          type = "object";
          additionalProperties = true;
        };
        secretFiles = {
          type = "object";
          additionalProperties.type = "string";
        };
      };
      variant = {
        discriminator = "implementation";
        fields = "fields";
        secrets = "secretFiles";
      };
      implementations = {
        Webhook = {
          url.type = "string";
          password.type = "secret";
        };
        Client = {
          password.type = "string";
          port.type = "integer";
          enabled.type = "boolean";
          mode = {
            type = "any";
            selectOptions = [
              {
                name = "Off";
                value = 0;
              }
              {
                name = "On";
                value = 2;
              }
            ];
          };
        };
      };
    }
  );
  evaluateRules = evaluateOption (
    import ../options.nix
      {
        inherit lib;
        variant = {
          group = "rules";
          discriminator = "kind";
          fields = "parameters";
        };
        implementations.Range.min.type = "integer";
      }
      {
        properties.rules = {
          type = "object";
          additionalProperties = {
            type = "object";
            properties = {
              kind.type = "string";
              parameters = {
                type = "object";
                additionalProperties = true;
              };
            };
          };
        };
      }
  );
  select =
    value:
    (evaluateProvider {
      local = {
        implementation = "Client";
        fields.mode = value;
      };
    }).local.fields.mode;
  range.rules.first = {
    kind = "Range";
    parameters.min = 0;
  };
  provider = {
    implementation = "Webhook";
    fields.url = "https://example.org";
    secretFiles.password = "/run/password";
  };
  client = {
    implementation = "Client";
    secretFiles = {
      password = "/run/password";
      mode = "/run/mode";
    };
  };
  nested = evaluateSection {
    settings.properties.items = {
      type = "array";
      minItems = 1;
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
  };
  evaluate = evaluateSection {
    settings.properties = {
      enabled.type = "boolean";
      path.type = "string";
      label = {
        type = "string";
        minLength = 1;
      };
      priority = {
        type = "integer";
        minimum = 1;
        maximum = 1000;
      };
      ratio = {
        type = "number";
        minimum = 0.5;
      };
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
assert
  (merged "second").account == {
    name = "reader";
    enabled = false;
  };
assert rejects merged "first";
assert rejects evaluateProvider { local.fields.password = "inline"; };
assert rejects evaluateProvider {
  local = {
    implementation = "Plugin";
    fields.password = "inline";
  };
};
assert
  (evaluateProvider {
    local = {
      implementation = "Client";
      fields.password = "public";
    };
  }).local.fields.password == "public";
assert evaluateProvider { local = provider; } == { local = provider; };
assert evaluateProvider { local = client; } == { local = client; };
assert rejects evaluateProvider {
  local = {
    implementation = "Client";
    secretFiles.port = "/run/port";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    secretFiles.url = "/run/url";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    fields.urll = "typo";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    fields.password = "inline";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    secretFiles.password = "relative";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    secretFiles.unknown = "/run/secret";
  };
};
assert rejects evaluateProvider {
  local = provider // {
    implementation = "Client";
  };
};
assert rejects evaluateProvider {
  local = {
    implementation = "Client";
    fields.port = "80";
  };
};
assert select 0 == 0;
assert
  select [
    0
    2
  ] == [
    0
    2
  ];
assert rejects select 1;
assert rejects select [
  0
  1
];
assert evaluateRules range == range;
assert rejects evaluateRules {
  rules.first = {
    kind = "Range";
    parameters.min = "low";
  };
};
assert rejects evaluateRules {
  rules.first = {
    kind = "Range";
    secretFiles.min = "/run/min";
  };
};
assert nested { items = [ { allowed = false; } ]; } == { items = [ { allowed = false; } ]; };
assert rejects nested { items = [ { allowed = "yes"; } ]; };
assert rejects nested { items = [ { allowed = null; } ]; };
assert rejects nested { items = [ { name = "missing"; } ]; };
assert nested { } == { };
assert rejects nested { items = [ ]; };
assert rejects nested {
  items = [
    { allowed = true; }
    {
      allowed = true;
      name = null;
    }
  ];
};
assert evaluateLabels { work-1 = { }; } == { work-1 = { }; };
assert (evaluateViews { views.main = true; }).views.main;
assert rejects evaluateViews { views.".." = true; };
assert rejects evaluateViews { views."a/b" = false; };
assert rejects evaluateLabels { Mixed = { }; };
assert rejects evaluateLabels { work.label = "another"; };
assert evaluate { } == { };
assert evaluate declared == declared;
assert evaluate (declared // { mode = null; }) == builtins.removeAttrs declared [ "mode" ];
assert rejected { mode = "never"; };
assert rejected { enabled = 1; };
assert rejected { label = ""; };
assert (evaluate { label = "é"; }).label == "é";
assert rejected { count = 2147483648; };
assert rejected { priority = 0; };
assert rejected { priority = 1001; };
assert rejected { ratio = 0.4; };
assert
  (evaluate {
    priority = 1000;
    ratio = 0.5;
  }).ratio == 0.5;
assert rejected { id = 1; };
runCommand "check-settings-options" { } "touch $out"
