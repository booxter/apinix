{
  callPackage,
  lib,
  yq-go,
}:
let
  generator = callPackage ./ts-json-schema-generator.nix { };
in
{
  inherit generator;
  javascript = ./javascript.cjs;
  compiler = "${generator}/lib/node_modules/ts-json-schema-generator/node_modules/typescript";
  # Read a bundled specification without starting the application.
  yaml = file: ''
    ${lib.getExe yq-go} -o=json '.' ${lib.escapeShellArg file} > openapi.json
  '';

  typescript =
    {
      src,
      file,
      symbol,
      output ? "settings.json",
    }:
    ''
      ${lib.getExe generator} \
        --path ${lib.escapeShellArg "${src}/${file}"} \
        --tsconfig ${src}/tsconfig.json \
        --type ${lib.escapeShellArg symbol} \
        --no-type-check --no-ref-encode \
        --out ${lib.escapeShellArg output}
    '';
}
