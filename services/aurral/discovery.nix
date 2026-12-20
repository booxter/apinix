{ aurral, callPackage, stdenvNoCC }:
let
  capture = callPackage ../../lib/capture.nix { };
in
# Use the same offline dependency tree as the server build. Its production
# install omits @types/node, which turns entire Hono responses into any.
stdenvNoCC.mkDerivation {
  pname = "aurral-upstream";
  inherit (aurral) version src pnpmDeps nativeBuildInputs postPatch;
  dontBuild = true;
  installPhase = ''
    dest="$out/${aurral.version}"
    mkdir -p "$dest"
    node ${./capture}/routes.cjs ${capture.compiler} "$PWD/tsconfig.json" "$dest/routes.json"
  '';
}
