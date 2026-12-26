{
  audiobookshelf,
  callPackage,
  lib,
  nodejs,
  runCommand,
}:
let
  capture = callPackage ../../nix/discovery { };
in
runCommand "audiobookshelf-upstream-${audiobookshelf.version}" { } ''
  cd ${audiobookshelf.src}
  dest="$out/${audiobookshelf.version}"
  mkdir -p "$dest"
  cp docs/openapi.json "$dest/"
  ${lib.getExe nodejs} ${./capture}/routes.cjs ${capture.compiler} ${capture.javascript} "$dest"
  ${lib.getExe nodejs} ${./capture}/models.cjs ${capture.compiler} ${capture.javascript} "$dest"
''
