{ lib }:
defaultFormat:
let
  absolutePath = lib.types.strMatching "/.*";
in
lib.types.coercedTo absolutePath (path: { inherit path; }) (
  lib.types.submodule {
    options = {
      path = lib.mkOption {
        type = absolutePath;
        description = "Absolute path to the private file.";
      };
      format = lib.mkOption {
        type = lib.types.enum (
          [
            "yaml"
            "json"
          ]
          ++ lib.optional (defaultFormat == "text") "text"
        );
        default = defaultFormat;
        description = "Format of the private file.";
      };
    };
  }
)
