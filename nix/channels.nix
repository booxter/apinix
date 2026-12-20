{
  stable = [
    "26.05"
    "26.11"
  ];
  unstableSince = "2026-05-01";
  multiverse = (builtins.getFlake "github:fzakaria/nixpkgs-multiverse").multiverse.x86_64-linux;
}
