# Only maintainer commands read the moving Multiverse index. Listing
# committed pins and evaluating NixOS modules never resolve it.
{
  service ? "",
  stable ? [
    "26.05"
    "26.11"
  ],
  local ? false,
  pins ? builtins.fromJSON (builtins.readFile ./releases.json),
  multiverse ? (builtins.getFlake "github:fzakaria/nixpkgs-multiverse").multiverse.x86_64-linux,
}:
let
  unstableSince = "2026-05-01";

  # Each offset points to the last unstable bump that carried the version.
  unstableReleases =
    name:
    let
      offsets = multiverse.index.attrs.${name} or { };
      latest = builtins.mapAttrs (_: offset: builtins.elemAt multiverse.revisions offset) offsets;
      recent = builtins.filter (v: latest.${v}.date >= unstableSince) (builtins.attrNames latest);
    in
    builtins.listToAttrs (
      map (version: {
        name = version;
        value = latest.${version}.rev;
      }) recent
    );

  # Multiverse exposes a package set for each stable tip, without history.
  stableReleases =
    name:
    builtins.foldl' (
      releases: channel:
      let
        packages = multiverse.at channel;
      in
      if packages ? ${name} then
        releases // { ${packages.${name}.version} = multiverse.releaseTips.${channel}.rev; }
      else
        releases
    ) { } stable;

  report =
    name:
    let
      known = pins.${name} or (throw "Unknown application ${name}");
      required = if local then { } else stableReleases name // unstableReleases name;
      describe = version: {
        inherit name version;
        rev = known.${version}.rev or required.${version};
        status =
          if !(known ? ${version}) then
            "missing"
          else if local || required ? ${version} then
            "supported"
          else
            "retained";
      };
    in
    map describe (builtins.attrNames (known // required));
in
if service == "" then builtins.concatMap report (builtins.attrNames pins) else report service
