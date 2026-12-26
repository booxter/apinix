{ pkgs, packages }:
let
  python = pkgs.python3.withPackages (p: [
    p.pip
    p.httpx
    p.jsonschema
    p.msgspec
    p.ruamel-yaml
  ]);
in
pkgs.runCommand "check-apinix-wheels" { nativeBuildInputs = [ python ]; } ''
  export HOME="$TMPDIR"
  python -m pip install --no-index --no-deps --target "$TMPDIR/site" \
    --find-links ${packages.wheels} ${pkgs.lib.escapeShellArgs packages.wheels.requirements}
  export PYTHONPATH="$TMPDIR/site"
  export PATH="$TMPDIR/site/bin:$PATH"
  apinix list-services | diff - <(${pkgs.lib.getExe packages.apinix} list-services)
  apinix schema jellyfin > schema.json
  echo 'settings: {ui: {showRelativeDates: false}}' > radarr.yaml
  apinix validate radarr --config radarr.yaml
  touch "$out"
''
