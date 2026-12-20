{
  schemas = _: pkgs: {
    aurral.upstream = {
      directory = "services/aurral/upstream/aurral";
      package = pkgs.callPackage ./discovery.nix { };
      openapi = false;
    };
  };
}
