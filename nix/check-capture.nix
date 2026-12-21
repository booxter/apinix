{
  capture,
  directory,
  version,
  implementation ? null,
}:
let
  # Use a fresh server state for a second independent capture.
  repeat = capture.overrideAttrs (old: {
    name = "${old.name}-repeat";
  });
in
''
  ${
    if implementation == null then
      ""
    else
      ''
        test "$(cat ${capture}/implementation)" = "${implementation}"
      ''
  }
  diff -qr ${capture} ${repeat}
  diff -qr ${../. + "/${directory}/${version}"} ${capture}/${version}
''
