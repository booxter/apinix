{
  audiobookshelf,
  callPackage,
  nodejs,
  runCommand,
}:
let
  capture = callPackage ../../lib/capture.nix { };
in
runCommand "audiobookshelf-upstream-${audiobookshelf.version}" { } ''
  cd ${audiobookshelf.src}
  dest="$out/${audiobookshelf.version}"
  mkdir -p "$dest"
  cp docs/openapi.json "$dest/"
  ${nodejs}/bin/node ${./capture}/routes.cjs ${capture.compiler} ${capture.javascript} "$dest"
  ${nodejs}/bin/node ${./capture}/models.cjs ${capture.compiler} ${capture.javascript} "$dest"
''
