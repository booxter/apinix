{
  schema,
  pins,
  version ? schema.packageVersion,
  capture ? schema.upstream.package,
}:
let
  inherit (schema.upstream) directory;
  implementation = schema.implementation version;
  compatibility = pins.${schema.name}.${version}.compatibility or { };

  # Use a fresh server state for a second independent capture.
  repeat = capture.overrideAttrs (old: {
    name = "${old.name}-repeat";
  });
in
assert
  (capture.compatibility or { }) == compatibility
  || throw "Discovery compatibility changed for ${directory}/${version}. Refresh the release pin.";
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
  diff -qr ${../../. + "/${directory}/${version}"} ${capture}/${version}
''
