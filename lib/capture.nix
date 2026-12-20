{
  callPackage,
  lib,
  yq-go,
}:
{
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
    let
      generator = callPackage ../nix/ts-json-schema-generator.nix { };
    in
    ''
      ${lib.getExe generator} \
        --path ${lib.escapeShellArg "${src}/${file}"} \
        --tsconfig ${src}/tsconfig.json \
        --type ${lib.escapeShellArg symbol} \
        --no-type-check --no-ref-encode \
        --out ${lib.escapeShellArg output}
    '';
}
