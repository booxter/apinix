import json
import os
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI
from openapi_spec_validator import validate

from apinix_aurral.schema import extract
from apinix_aurral.schema.coverage import REVIEWED
from apinix_aurral.schema.openapi import discover
from apinix_schema.coverage import operations


def test_discovered_operations() -> None:
    known: set[str] = set()
    for source in Path(os.environ["AURRAL_UPSTREAM"]).iterdir():
        api = discover(source)
        validate(api)
        extract(OpenAPI.model_validate(api), source.name)
        known.update(operations(OpenAPI.model_validate(api)))
        info = api["info"]
        assert isinstance(info, dict)
        assert info["version"] == source.name
        paths = api["paths"]
        assert isinstance(paths, dict)
        entries = {
            operation["x-apinix-source"]["operation"]
            for methods in paths.values()
            for operation in methods.values()
        }
        routes = json.loads((source / "routes.json").read_bytes())
        assert entries == set(routes)
        manifests = json.loads((source / "models/plugins.json").read_bytes())
        for plugin in manifests:
            operation = paths[f"/plugins/{plugin['id']}"]["put"]
            assert not operation["parameters"]
            body = operation["requestBody"]["content"]["application/json"]["schema"]
            settings = body["properties"]["settings"]
            assert settings["$ref"] == f"#/components/schemas/Plugin.{plugin['id']}"
        responses = paths["/settings"]["get"]["responses"]
        settings = responses["200"]
        fields = settings["content"]["application/json"]["schema"]["properties"]
        security = fields["security"]["properties"]
        bypass = security["localNetworkBypass"]["properties"]
        assert bypass["enabled"]["type"] == "boolean"
        assert fields["qualityProfile"]["properties"]["order"]["type"] == "array"
        if "/auth/connect-exchange" not in paths:
            continue
        body = paths["/auth/connect-exchange"]["post"]["requestBody"]
        token = body["content"]["application/json"]["schema"]["properties"]["assertion"]
        assert token["minLength"] > 0
    assert not REVIEWED - known


def test_new_write_requires_review(tmp_path: Path) -> None:
    source = next(Path(os.environ["AURRAL_UPSTREAM"]).iterdir())
    routes = json.loads((source / "routes.json").read_bytes())
    routes["POST /new"] = routes["POST /settings"]
    (tmp_path / "routes.json").write_text(json.dumps(routes))
    (tmp_path / "models").symlink_to(source / "models")
    with pytest.raises(ValueError, match="POST /new"):
        extract(OpenAPI.model_validate(discover(tmp_path)), source.name)
