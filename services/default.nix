let
  all = {
    audiobookshelf = import ./audiobookshelf;
    aurral = import ./aurral;
    jellyfin = import ./jellyfin;
    seerr = import ./seerr;
    servarr = import ./servarr;
  };
in
{
  inherit all;
  configured = builtins.removeAttrs all (
    builtins.filter (name: !(all.${name} ? module)) (builtins.attrNames all)
  );
}
