import os
from pathlib import Path

import pytest
from jsonschema import Draft7Validator
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_seerr.schema import extract
from apinix_seerr.schema.openapi import child, discover


@pytest.fixture(params=sorted(Path(os.environ["SEERR_UPSTREAM"]).glob("*/v*")))
def source(request: pytest.FixtureRequest) -> Path:
    return request.param


def test_private_options(source: Path) -> None:
    schema = extract(OpenAPI.model_validate(discover(source)), source.parent.name)
    webhook = Draft7Validator(
        child(schema, "sections", "notificationsWebhook", "settings")
    )
    header = {"key": "Token", "valueFile": "/run/token"}
    assert webhook.is_valid({"options": {"customHeaders": [header]}})
    assert not webhook.is_valid(
        {"options": {"customHeaders": [{"key": "Token", "value": "plain"}]}}
    )
    assert not webhook.is_valid({"options": {"webhookUrl": "plain"}})
    network = Draft7Validator(child(schema, "sections", "network", "settings"))
    assert network.is_valid({"proxy": {"passwordFile": "/run/password"}})
    assert not network.is_valid({"proxy": {"password": "plain"}})


def test_unclassified_route(source: Path) -> None:
    api = OpenAPI.model_validate(discover(source))
    api.paths["/other"] = api.paths["/settings/main"]
    with pytest.raises(ValueError, match="POST /other"):
        extract(api, source.parent.name)


def test_removed_route(source: Path) -> None:
    api = OpenAPI.model_validate(discover(source))
    del api.paths["/settings/discover/reset"]
    with pytest.raises(ValueError, match=r"Stale.*GET /settings/discover/reset"):
        extract(api, source.parent.name)
