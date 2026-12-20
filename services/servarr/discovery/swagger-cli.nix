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
  net8 = hash: {
    inherit hash;
    sdk = combinePackages [
      sdk_10_0
      sdk_8_0
    ];
    runtime = aspnetcore_8_0;
    framework = "net8.0";
  };
  releases = {
    "6.6.2" = net8 "sha256-66syxi9qW9Hg5heZy7nqFkdo3/mDjzA4iVefEQEuHzI=";
    "8.1.4" = net8 "sha256-oaQ32g0mkUr1XKC68pAye5grUC8qtFoR1ZEbbCg+MXw=";
    "9.0.6" = net8 "sha256-8zBhYnm1KlMfhbvXZuwFFg7cpp7Fo9Ee7aDib1Hh2Bw=";
    "10.3.1" = {
      hash = "sha256-UBmmdtNTCDPDzO+M2fcXLuFUcLVMRoOQWmEtgvOuQJo=";
      sdk = sdk_10_0;
      runtime = aspnetcore_10_0;
      framework = "net10.0";
    };
  };
  inherit (releases.${version})
    hash
    sdk
    runtime
    framework
    ;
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
  # The CLI predates "list". Read the same SwaggerDocs registry used by
  # the document provider without assuming a particular API version.
  patches = if version == "6.6.2" then [ ./swagger/6.6.2-list.patch ] else [ ];
  # The solution's coverage tools aren't needed to build the CLI.
  postPatch = "rm -f .config/dotnet-tools.json";
  projectFile = "src/Swashbuckle.AspNetCore.Cli/Swashbuckle.AspNetCore.Cli.csproj";
  nugetDeps = ./swagger + "/${version}.json";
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
