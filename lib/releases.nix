{
  family,
  applications,
  generate,
}:
let
  directory = name: "services/${family}/schemas/${name}";
in
{
  releases =
    pkgs:
    builtins.mapAttrs (
      name: policy:
      pkgs.callPackage ./versions.nix { } (
        policy
        // {
          directory = ../. + "/${directory name}";
          packageVersion = pkgs.${name}.version;
        }
      )
    ) applications;

  schemas =
    pkgs:
    builtins.mapAttrs (name: _: {
      package = generate pkgs name;
      directory = directory name;
    }) applications;
}
