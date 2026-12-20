{
  imports = map (import ./module.nix) (builtins.attrNames (import ./applications.nix));
}
