{ lib }:
option: settings:
(lib.evalModules {
  modules = [
    { options.settings = option; }
    { config = { inherit settings; }; }
  ];
}).config.settings
