{
  schemas = _: discoveryPkgs: {
    seerr.upstream = {
      directory = "services/seerr/upstream/seerr";
      package = discoveryPkgs.callPackage ./discovery.nix { };
    };
  };
}
