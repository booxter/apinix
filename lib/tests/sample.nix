let
  values = import ./values.nix;
  sample =
    field:
    if field ? enum then
      builtins.head field.enum
    else if field == true || !(field ? type) then
      "sample"
    else if field ? selectOptions then
      (builtins.head field.selectOptions).value
    else if field.type == "any" then
      "example"
    else if field.pattern or null == "^/" then
      "/run/secret"
    else if field.type == "array" then
      [ (sample field.items) ]
    else if field.type == "object" && (field ? properties || !(field ? additionalProperties)) then
      builtins.mapAttrs (_: sample) (field.properties or { })
    else if field.type == "object" then
      { example = sample field.additionalProperties; }
    else
      builtins.head (values field);
in
sample
