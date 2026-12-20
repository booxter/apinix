let
  configured = {
    jellyfin = import ./jellyfin;
    servarr = import ./servarr;
  };
in
{
  inherit configured;
  all = configured // {
    seerr = import ./seerr;
  };
}
