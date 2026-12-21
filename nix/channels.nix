{
  stable = [
    "26.11"
  ];
  unstableSince = "2026-12-03";
  multiverse = (builtins.getFlake "github:fzakaria/nixpkgs-multiverse").multiverse.x86_64-linux;
}
