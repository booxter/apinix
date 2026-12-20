import shutil
from pathlib import Path

import pytest
from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_jellyfin.schema import SECRETS, sections
from apinix_jellyfin.schema.resources import resources
from apinix_jellyfin.schema.server import discover
from apinix_schema.openapi import RequestFields


def test_wrapped_request_and_nested_settings() -> None:
    body = {
        "application/json": {
            "schema": {"allOf": [{"$ref": "#/components/schemas/Settings"}]}
        }
    }
    model = {
        "type": "object",
        "properties": {
            "ReadOnly": {"type": "string", "readOnly": True},
            "Paths": {"type": "array", "items": {"type": "string"}},
        },
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/settings": {
                    "post": {
                        "requestBody": {"content": body},
                        "responses": {"204": {"description": "Updated"}},
                    }
                }
            },
            "components": {"schemas": {"Settings": model}},
        }
    )
    assert RequestFields(api).posted("/settings") == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"Paths": {"type": "array", "items": {"type": "string"}}},
    }


def test_configuration_credentials_stay_out_of_settings() -> None:
    def settings(*names: str) -> dict[str, object]:
        return {
            "type": "object",
            "properties": {name: {"type": "string"} for name in names},
        }

    responses = {"responses": {"200": {"description": "OK"}}}
    update = {
        "post": responses
        | {
            "requestBody": {
                "content": {"application/json": {"schema": settings("Name")}}
            }
        }
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/System/Configuration": update,
                "/System/Configuration/Branding": update,
                "/System/Configuration/{key}": {"get": responses, "post": responses},
            },
            "components": {
                "schemas": {
                    "EncodingOptions": settings("Preset", "Password"),
                    "MetadataConfiguration": settings("Default"),
                    "NetworkConfiguration": settings("BaseUrl", "CertificatePassword"),
                    "ListingsProviderInfo": settings("RecordingPath", "Password"),
                    "XbmcMetadataOptions": settings("ReleaseDateFormat"),
                }
            },
        }
    )
    models = sections(
        api,
        {
            "network": "NetworkConfiguration",
            "livetv": "ListingsProviderInfo",
            "custom": "EncodingOptions",
        },
    )
    assert "custom" in models
    for section, allowed in [
        ("custom", {"Preset", "Password"}),
        ("network", {"BaseUrl", "CertificatePasswordFile"}),
        ("livetv", {"RecordingPath", "PasswordFile"}),
    ]:
        entry = models[section]
        assert isinstance(entry, dict)
        properties = entry["settings"]["properties"]
        assert isinstance(properties, dict)
        assert set(properties) == allowed


def test_failed_startup() -> None:
    executable = shutil.which("false")
    assert executable
    with pytest.raises(RuntimeError, match="exited during startup"):
        discover(Path(executable))


def test_user_policy_can_be_partially_declared() -> None:
    model = {
        "type": "object",
        "required": ["AuthenticationProviderId"],
        "properties": {
            "LibraryOptions": {"type": "string"},
            "CustomName": {"type": "string"},
            "Client": {"type": "string"},
            "Id": {"type": "string"},
            "AuthenticationProviderId": {"type": "string"},
            "EnabledFolders": {"type": "array", "items": {"type": "string"}},
        },
    }
    post = {
        "post": {
            "requestBody": {"content": {"application/json": {"schema": model}}},
            "responses": {"204": {"description": "Updated"}},
        }
    }
    api = OpenAPI.model_validate(
        {
            "openapi": "3.0.4",
            "info": {"title": "Test", "version": "1"},
            "paths": {
                "/Library/VirtualFolders": post,
                "/Devices/Options": post,
                "/ScheduledTasks/{taskId}/Triggers": {
                    "post": {
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {"type": "array", "items": model}
                                }
                            }
                        },
                        "responses": {"204": {"description": "OK"}},
                    }
                },
                "/Users/{userId}/Policy": post,
                "/Users/Configuration": post,
                "/DisplayPreferences/{displayPreferencesId}": post,
            },
            "components": {
                "schemas": {
                    "PluginStatus": {
                        "type": "string",
                        "enum": [
                            "Active",
                            "Disabled",
                            "Restart",
                            "Superseded",
                            "Superceded",
                        ],
                    },
                    "CollectionTypeOptions": {"type": "string", "enum": ["movies"]},
                }
            },
        }
    )
    collections = resources(RequestFields(api, SECRETS))
    tasks = collections["scheduledTasks"]["settings"]["properties"]
    assert isinstance(tasks, dict)
    assert tasks["triggers"]["items"]["required"] == ["AuthenticationProviderId"]
    devices = collections["devices"]["settings"]["properties"]
    assert devices == {"CustomName": {"type": "string"}}
    settings = collections["users"]["settings"]
    assert isinstance(settings, dict)
    properties = settings["properties"]
    assert isinstance(properties, dict)
    policy = properties["policy"]
    assert not policy.get("required")
    assert "enabledFolderNames" in policy["properties"]
    assert "Password" not in properties
