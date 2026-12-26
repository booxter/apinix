script:
{ pkgs, ... }:
{
  environment = {
    systemPackages = [ (pkgs.python3.withPackages (ps: [ ps.httpx ])) ];
    etc."apinix-test/service.py".source = ./service.py;
    etc."apinix-test/test.py" = {
      source = script;
      # Python resolves symlinks before looking for imports beside the script.
      mode = "0444";
    };
  };
}
