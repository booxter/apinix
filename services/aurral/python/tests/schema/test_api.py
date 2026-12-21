import json
import os
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI
from openapi_schema_validator import OAS30WriteValidator
from openapi_spec_validator import validate

from apinix_aurral.schema import extract
from apinix_aurral.schema.coverage import REVIEWED
from apinix_aurral.schema.openapi import discover
from apinix_schema.coverage import operations
from apinix_schema.enrich import child, request
from apinix_schema.fields import properties


@pytest.mark.parametrize(
    "source", sorted(Path(os.environ["AURRAL_UPSTREAM"]).iterdir())
)
def test_creation_and_plugin_inputs(source: Path) -> None:
    api = discover(source)
    paths = child(api, "paths")
    account = OAS30WriteValidator(request(paths, "/users"))
    account.validate({"username": "reader", "password": "test-password"})
    assert not account.is_valid({"username": "reader"})
    assert not account.is_valid({"password": "test-password"})

    body = request(paths, "/plugins/lidarr", "put")
    plugin = OAS30WriteValidator({"components": api["components"], **body})
    plugin.validate({"settings": {"inheritMonitoringDefaults": True}})
    assert not plugin.is_valid({"settings": {"inheritMonitoringDefaults": 1}})
    generic = OAS30WriteValidator(request(paths, "/plugins/{id}", "put"))
    generic.validate({"settings": {"other": 1}})


def test_discovered_operations() -> None:
    known: set[str] = set()
    for source in Path(os.environ["AURRAL_UPSTREAM"]).iterdir():
        api = discover(source)
        validate(api)
        document = OpenAPI.model_validate(api)
        result = extract(document, source.name)
        known.update(operations(document))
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
        plugins = properties(child(result, "resources", "plugins", "settings"))
        assert set(plugins) == {plugin["id"] for plugin in manifests}
        for plugin in manifests:
            operation = paths[f"/plugins/{plugin['id']}"]["put"]
            assert all(p["in"] != "path" for p in operation["parameters"])
            settings = properties(properties(plugins[plugin["id"]])["settings"])
            assert {field.get("secretFor", key) for key, field in settings.items()} == {
                item["key"] for item in plugin.get("settings", [])
            }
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
