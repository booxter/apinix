jellyfin:
let
  # Backport Swashbuckle #4129 until Jellyfin ships 10.3.0. With older
  # versions XML file order decides whether a type hides a property summary.
  swashbuckleVersion = "10.3.0";
  swashbuckle = {
    "Swashbuckle.AspNetCore" = "sha256-fI8yKhEuoLRJtQ2imBCgLujzrLRinshYmQu+FAra7BU=";
    "Swashbuckle.AspNetCore.ReDoc" = "sha256-kUggyyCOx373FqWyneuXH57uvbbdxsKIAfk6PHXzm/k=";
    "Swashbuckle.AspNetCore.Swagger" = "sha256-9N1a0Bawa4BmcpoOXfs67yvSPnlSyyJOBjiH80Fy5zg=";
    "Swashbuckle.AspNetCore.SwaggerGen" = "sha256-rMUQQuuIWpsf0aW97FA4Pg7ILDbHtE2E1Y3h9/4J8Os=";
    "Swashbuckle.AspNetCore.SwaggerUI" = "sha256-+ulNdMXoRT4tolOqD+uokroWVteH2HHtRDqzZyOo3N0=";
  };
  upgrade =
    input:
    if swashbuckle ? ${input.pname or ""} then
      input.override {
        version = swashbuckleVersion;
        hash = swashbuckle.${input.pname};
      }
    else
      input;
in
jellyfin.overrideAttrs (old: {
  buildInputs = map upgrade old.buildInputs;
  postPatch = (old.postPatch or "") + ''
    substituteInPlace Directory.Packages.props \
      --replace-fail 'Swashbuckle.AspNetCore" Version="10.2.3"' 'Swashbuckle.AspNetCore" Version="${swashbuckleVersion}"' \
      --replace-fail 'Swashbuckle.AspNetCore.ReDoc" Version="10.2.3"' 'Swashbuckle.AspNetCore.ReDoc" Version="${swashbuckleVersion}"'
  '';
})
