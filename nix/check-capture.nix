{
  capture,
  directory,
  version,
}:
let
  # Use a fresh server state for a second independent capture.
  repeat = capture.overrideAttrs (old: {
    name = "${old.name}-repeat";
  });
in
''
  diff -qr ${capture} ${repeat}
  diff -qr ${../. + "/${directory}/${version}"} ${capture}/${version}
''
