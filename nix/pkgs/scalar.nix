{
  fetchurl,
  runCommand,
  gnutar,
  gzip,
}:
let
  version = "1.89.0";
  archive = fetchurl {
    url = "https://registry.npmjs.org/@scalar/api-reference/-/api-reference-${version}.tgz";
    hash = "sha256-chlLj6eIdIY5vizJKh7cX8U+MpkR+/f1vsrCyiU7DOI=";
  };
in
runCommand "scalar-api-reference-${version}"
  {
    nativeBuildInputs = [
      gnutar
      gzip
    ];
  }
  ''
    tar -xzf ${archive} package/LICENSE package/dist/browser
    mkdir -p "$out"
    cp package/LICENSE package/dist/browser/standalone.js "$out/"
    cp -r package/dist/browser/chunks "$out/"
    find "$out" -name '*.map' -delete
  ''
