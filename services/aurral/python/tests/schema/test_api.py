import json
import os
from pathlib import Path

from openapi_spec_validator import validate

from apinix_aurral.schema.openapi import discover


def test_discovered_operations() -> None:
    for source in Path(os.environ["AURRAL_UPSTREAM"]).iterdir():
        api = discover(source)
        validate(api)
        paths = api["paths"]
        assert isinstance(paths, dict)
        operations = [
            operation["x-apinix-source"]["operation"]
            for methods in paths.values()
            for operation in methods.values()
        ]
        routes = json.loads((source / "routes.json").read_bytes())
        assert sorted(operations) == sorted(routes)
        settings = paths["/settings"]["get"]["responses"]["200"]
        fields = settings["content"]["application/json"]["schema"]["properties"]
        assert fields["security"]["properties"]["aurralAccounts"]["type"] == "boolean"
        assert fields["qualityProfile"]["properties"]["order"]["type"] == "array"
        body = paths["/auth/connect-exchange"]["post"]["requestBody"]
        token = body["content"]["application/json"]["schema"]["properties"]["assertion"]
        assert token["minLength"] > 0
