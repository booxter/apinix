import json
import os
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI
from openapi_spec_validator import validate

from apinix_aurral.schema import translate
from apinix_aurral.schema.coverage import REVIEWED
from apinix_aurral.schema.openapi import ROUTERS, discover
from apinix_schema.coverage import operations


def implementation(source: Path) -> str:
    releases = json.loads(Path(os.environ["APINIX_RELEASES"]).read_bytes())
    return releases["aurral"][source.name]["implementation"]


def test_discovered_operations() -> None:
    known: set[str] = set()
    active: set[str] = set()
    for source in Path(os.environ["AURRAL_UPSTREAM"]).iterdir():
        router = implementation(source)
        active.add(router)
        api = discover(source, "1.2.3-test", router)
        validate(api)
        known.update(operations(OpenAPI.model_validate(api)))
        info = api["info"]
        assert isinstance(info, dict)
        assert info["version"] == "1.2.3-test"
        paths = api["paths"]
        assert isinstance(paths, dict)
        entries = [
            operation["x-apinix-source"]["operation"]
            for methods in paths.values()
            for operation in methods.values()
        ]
        routes = json.loads((source / "routes.json").read_bytes())
        assert sorted(entries) == sorted(routes)
        responses = paths["/settings"]["get"]["responses"]
        if router == "express":
            body = paths["/settings"]["post"]["requestBody"]
            fields = body["content"]["application/json"]["schema"]["properties"]
            clients = fields["integrations"]["properties"]
            assert clients["slskd"]["properties"]["apiKey"]["format"] == "password"
            continue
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
    assert active == set(ROUTERS)
    assert not REVIEWED - known


def test_new_write_requires_review(tmp_path: Path) -> None:
    source = next(Path(os.environ["AURRAL_UPSTREAM"]).iterdir())
    routes = json.loads((source / "routes.json").read_bytes())
    routes["POST /new"] = routes["POST /settings"]
    (tmp_path / "routes.json").write_text(json.dumps(routes))
    (tmp_path / "models").symlink_to(source / "models")
    with pytest.raises(ValueError, match="POST /new"):
        list(translate(tmp_path, implementation=implementation(source)))
