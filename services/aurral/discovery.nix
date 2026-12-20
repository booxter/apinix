{
  aurral,
  aurralPlugins,
  callPackage,
  stdenvNoCC,
  jq,
}:
let
  capture = callPackage ../../lib/capture.nix { };
in
# Use the same offline dependency tree as the server build. Its production
# install omits @types/node, which turns entire Hono responses into any.
stdenvNoCC.mkDerivation {
  name = "aurral-upstream-${aurral.version}";
  inherit (aurral)
    src
    pnpmDeps
    nativeBuildInputs
    postPatch
    ;
  dontBuild = true;
  installPhase = ''
    dest="$out/${aurral.version}"
    mkdir -p "$dest/models"
    node ${./capture}/routes.cjs ${capture.compiler} "$PWD/tsconfig.json" \
      "$dest/routes.json" "$dest/models/registry.json"
    ${jq}/bin/jq -sS . ${aurralPlugins.lidarr.src}/*/manifest.json > "$dest/models/plugins.json"
  '';
}
