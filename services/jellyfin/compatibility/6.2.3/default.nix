jellyfin:
jellyfin.overrideAttrs (old: {
  patches = (old.patches or [ ]) ++ [ ./merge-xml-comments.patch ];
})
