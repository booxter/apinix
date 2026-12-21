import os
from pathlib import Path

import pytest
from jsonschema import Draft7Validator
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.coverage import managed_routes, operations
from apinix_schema.openapi import RequestFields
from apinix_seerr.schema import SECRETS, extract, resources, settings
from apinix_seerr.schema.coverage import BULK, REVIEWED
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


def test_reviewed_operations_exist() -> None:
    releases = Path(os.environ["SEERR_UPSTREAM"]).glob("*/v*")
    unmanaged: set[str] = set()
    for directory in releases:
        api = OpenAPI.model_validate(discover(directory))
        fields = RequestFields(api, SECRETS)
        managed = managed_routes(settings(fields), resources(fields))
        unmanaged.update(operations(api) - managed)
    assert not (REVIEWED | BULK) - unmanaged


def test_bulk_library_updates_are_never_used(source: Path) -> None:
    api = OpenAPI.model_validate(discover(source))
    for server in ("plex", "jellyfin"):
        path = f"/settings/{server}/library/{{libraryId}}"
        if path in api.paths:
            api.paths[path].put = None
    schema = extract(api, source.parent.name)
    resources = child(schema, "resources")
    assert "plexLibraries" not in resources
    assert "jellyfinLibraries" not in resources
