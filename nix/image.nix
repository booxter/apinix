{ pkgs, python }:
pkgs.dockerTools.buildLayeredImage {
  name = "apinix";
  tag = python.version;
  contents = [ pkgs.dockerTools.caCertificates ];
  extraCommands = ''
    mkdir -p state tmp
    chmod 1777 tmp
  '';
  fakeRootCommands = ''
    chown 10001:10001 state
    chmod 700 state
  '';
  config = {
    Entrypoint = [ (pkgs.lib.getExe python.runtime) ];
    User = "10001:10001";
    Env = [
      "HOME=/state"
      "XDG_STATE_HOME=/state"
    ];
    WorkingDir = "/state";
  };
}
