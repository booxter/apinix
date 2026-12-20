field:
let
  samples = {
    boolean = [
      false
      true
    ];
    integer = [
      1
      2
    ];
    number = [
      1.5
      2.5
    ];
    string = [
      "alpha"
      "beta"
    ];
  };
in
field.enum or samples.${field.type}
