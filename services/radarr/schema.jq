def resolve($spec):
  if .["$ref"] then
    .["$ref"] | split("/") as $parts |
    if $parts[:3] != ["#", "components", "schemas"] then
      error("unsupported reference: \(.)")
    else
      $spec | getpath($parts[1:]) // error("missing schema: \($parts)")
    end
  else . end;

. as $spec |
"/api/v3/config/mediamanagement" as $path |
if .paths[$path].get == null then error("missing GET \($path)") end |
.paths[$path + "/{id}"].put.requestBody.content["application/json"].schema |
resolve($spec) |
if .type != "object" then error("missing settings model") end |
# Radarr expects the live ID on update. Null declarations mean omission.
# Migration 167 removed pathsDefaultStatic. The DTO still advertises it,
# but MediaManagementConfigResourceMapper never reads it from settings.
.properties |= (del(.id, .pathsDefaultStatic) | with_entries(
  .value |= resolve($spec) |
  select(.value.readOnly != true) |
  .value |= del(.nullable) |
  if .value.format == "int32" then
    .value += {minimum: -2147483648, maximum: 2147483647}
  end
)) |
{version: $version, path: $path, settings: (. + {additionalProperties: false})}
