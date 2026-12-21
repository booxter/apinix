import ../../lib/releases.nix {
  family = "audiobookshelf";
  applications.audiobookshelf = { };
  discover =
    pkgs: servicePkgs: _:
    pkgs.callPackage ./discovery.nix { inherit (servicePkgs) audiobookshelf; };
}
