{
  buildDotnetModule,
  dotnetCorePackages,
  fetchFromGitHub,
}:
version:
let
  inherit (dotnetCorePackages)
    sdk_8_0
    sdk_10_0
    aspnetcore_8_0
    aspnetcore_10_0
    combinePackages
    ;
  directory = ./swagger + "/${version}";
  release = import directory;
  targets = {
    "net8.0" = {
      sdk = combinePackages [
        sdk_10_0
        sdk_8_0
      ];
      runtime = aspnetcore_8_0;
    };
    "net10.0" = {
      sdk = sdk_10_0;
      runtime = aspnetcore_10_0;
    };
  };
  inherit (release) hash framework;
  inherit (targets.${framework}) sdk runtime;
in
buildDotnetModule {
  pname = "swagger-cli";
  inherit version;
  src = fetchFromGitHub {
    owner = "domaindrivendev";
    repo = "Swashbuckle.AspNetCore";
    tag = "v${version}";
    inherit hash;
  };
  patches = release.patches or [ ];
  # The solution's coverage tools aren't needed to build the CLI.
  postPatch = "rm -f .config/dotnet-tools.json";
  projectFile = "src/Swashbuckle.AspNetCore.Cli/Swashbuckle.AspNetCore.Cli.csproj";
  nugetDeps = directory + "/deps.json";
  dotnet-sdk = sdk;
  dotnet-runtime = runtime;
  dotnetFlags = [
    "-p:DefaultTargetFrameworks=${framework}"
    "-p:TargetFrameworks=${framework}"
    "-p:TargetFramework=${framework}"
    "-p:EnableAotAnalyzer=false"
  ];
  executables = [ "dotnet-swagger" ];
  # The CLI re-executes itself with the application’s dependency graph.
  makeWrapperArgs = [
    "--prefix"
    "PATH"
    ":"
    "${runtime}/bin"
  ];
}
