{
  aurral,
  aurralPlugins,
  callPackage,
  stdenvNoCC,
  nodejs,
  jq,
  lib,
}:
let
  capture = callPackage ../../lib/capture.nix { };
in
# Use the same offline dependency tree as the server build. Its production
# install omits @types/node, which turns entire Hono responses into any.
stdenvNoCC.mkDerivation {
  name = "aurral-upstream-${aurral.version}";
  inherit (aurral) src;
  nativeBuildInputs = if aurral ? pnpmDeps then aurral.nativeBuildInputs else [ nodejs ];
  pnpmDeps = aurral.pnpmDeps or null;
  pnpmWorkspaces = aurral.pnpmWorkspaces or [ ];
  postPatch = aurral.postPatch or "";
  dontBuild = true;
  installPhase = ''
    dest="$out/${aurral.version}"
    mkdir -p "$dest/models"
    node ${./capture}/hono.cjs ${capture.compiler} "$PWD/tsconfig.json" \
      "$dest/routes.json" "$dest/models/registry.json" ${capture.javascript}
    ${lib.optionalString (aurralPlugins ? lidarr) ''
      ${jq}/bin/jq -sS . ${aurralPlugins.lidarr.src}/*/manifest.json > "$dest/models/plugins.json"
    ''}
  '';
}
