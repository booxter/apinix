import os
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_jellyfin.schema import discover, sections
from apinix_jellyfin.schema.resources import resources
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
    source = next(Path(os.environ["JELLYFIN_UPSTREAM"]).iterdir())
    api = OpenAPI.model_validate(discover(source))
    models = sections(api)
    network = models["network"]["settings"]["properties"]
    assert isinstance(network, dict)
    assert "CertificatePasswordFile" in network
    assert "CertificatePassword" not in network
    database = models["database"]["settings"]["properties"]
    assert isinstance(database, dict)
    provider = database["CustomProviderOptions"]["properties"]
    assert "ConnectionStringFile" in provider
    assert "ConnectionString" not in provider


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
                "/Library/VirtualFolders": post
                | {
                    "parameters": [
                        {
                            "name": "collectionType",
                            "in": "query",
                            "schema": {
                                "$ref": "#/components/schemas/CollectionTypeOptions"
                            },
                        }
                    ]
                },
                "/Packages/Installed/{name}": {
                    "post": {
                        "parameters": [
                            {
                                "name": "name",
                                "in": "path",
                                "required": True,
                                "schema": {"type": "string"},
                            }
                        ],
                        "responses": {},
                    }
                },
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
                "/Users/New": {
                    "post": {
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "Password": {
                                                "type": "string",
                                                "format": "password",
                                            }
                                        },
                                    }
                                }
                            }
                        },
                        "responses": {"200": {"description": "Created"}},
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
    collections = resources(RequestFields(api))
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
