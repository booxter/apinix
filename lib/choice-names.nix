{ lib }:
options:
let
  # Some Prowlarr categories share a label but have different IDs.
  groups = lib.groupBy (item: item.name) options;
  unique = lib.filterAttrs (_: items: builtins.length items == 1) groups;
in
lib.mapAttrs (_: items: (builtins.head items).value) unique
