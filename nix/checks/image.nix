{ pkgs, packages }:
pkgs.runCommand "check-apinix-image"
  {
    nativeBuildInputs = [
      pkgs.skopeo
      pkgs.umoci
      pkgs.jq
      pkgs.proot
    ];
  }
  ''
    export HOME="$TMPDIR"
    skopeo --tmpdir "$TMPDIR" --insecure-policy copy docker-archive:${packages.image} oci:layout:apinix
    umoci unpack --rootless --image layout:apinix bundle
    jq -e '.process.user.uid == 10001' bundle/config.json
    entrypoint=$(jq -r '.process.args[0]' bundle/config.json)
    proot -r bundle/rootfs -w /state "$entrypoint" list-services | diff - <(${pkgs.lib.getExe packages.apinix} list-services)
    touch "$out"
  ''
