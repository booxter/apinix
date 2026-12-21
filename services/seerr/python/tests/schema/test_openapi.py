import json
import os
from pathlib import Path

import pytest
from openapi_spec_validator import validate

from apinix_seerr.schema.openapi import child, discover


@pytest.mark.parametrize(
    "source", sorted(Path(os.environ["SEERR_UPSTREAM"]).glob("*/v*"))
)
def test_discovered_api(source: Path) -> None:
    api = discover(source)
    validate(api)
    upstream = json.loads((source / "openapi.json").read_bytes())
    paths = child(api, "paths")
    assert paths.keys() == upstream["paths"].keys()
    main = child(paths, "/settings/main", "post", "requestBody")
    fields = child(main, "content", "application/json", "schema", "properties")
    assert "defaultQuotas" in fields
    assert child(fields, "apiKey")["readOnly"]
    assert paths["/status"] == upstream["paths"]["/status"]
    assert "requestBody" in child(paths, "/overrideRule", "post")
    assert "requestBody" not in upstream["paths"]["/overrideRule"]["post"]
    schemas = child(api, "components", "schemas")
    assert "DiscoveredAllSettings" not in schemas
    assert child(schemas, "DiscoveredBlocklistAdd")["required"] == [
        "tmdbId",
        "mediaType",
        "user",
    ]
    assert "port" in child(schemas, "DiscoveredJellyfinLogin", "properties")
    assert "sonarrServiceId" in child(schemas, "DiscoveredUpdateRule", "properties")
    assert "defaultQuotas" in child(schemas, "DiscoveredMainSettings", "properties")
    assert "embedPoster" in child(
        schemas, "DiscoveredNotificationAgentTelegram", "properties"
    )
    network = child(paths, "/settings/network", "get", "responses", "200")
    assert child(network, "content", "application/json", "schema") == {
        "$ref": "#/components/schemas/DiscoveredNetworkSettings"
    }
    origin = child(schemas, "DiscoveredNetworkSettings", "x-apinix-source")
    assert origin["symbol"] == "NetworkSettings"

    metadata = child(paths, "/settings/metadatas", "put", "requestBody")
    ref = child(metadata, "content", "application/json", "schema")["$ref"]
    assert isinstance(ref, str)
    assert set(child(schemas, ref.split("/")[-1], "properties")) == {"tv", "anime"}
