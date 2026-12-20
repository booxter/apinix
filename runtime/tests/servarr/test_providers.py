from pathlib import Path

import pytest

from apinix.reconcile import Settings
from apinix.servarr.credentials import Credentials
from apinix.servarr.providers import named_fields, provider_settings, select_template


def test_provider_template() -> None:
    template: Settings = {
        "implementation": "One",
        "fields": [
            {"name": "enabled", "type": "checkbox"},
            {"name": "other", "value": 42},
        ],
    }
    desired: Settings = {"implementation": "One", "fields": {"enabled": True}}
    base = select_template([template], desired)
    credentials = Credentials(None, b"key")
    updated = provider_settings("test", base, desired, credentials)
    fields = named_fields(updated)
    assert fields["enabled"]["value"] is True
    assert fields["other"]["value"] == 42
    assert "value" not in named_fields(template)["enabled"]

    with pytest.raises(ValueError, match="ambiguous"):
        select_template([template, template], desired)
    with pytest.raises(ValueError, match="Unknown"):
        provider_settings("test", base, {"fields": {"typo": 1}}, credentials)
    with pytest.raises(TypeError, match="boolean"):
        provider_settings("test", base, {"fields": {"enabled": 1}}, credentials)


def test_generic_indexer_excludes_tracker_presets() -> None:
    tracker = {"implementation": "Newznab", "name": "Example"}
    generic = tracker | {"name": "Generic Newznab"}
    assert select_template([tracker, generic], {"implementation": "Newznab"}) == generic


def test_masked_credentials_and_rotation(tmp_path: Path) -> None:
    source = tmp_path / "password"
    source.write_text("first-secret\n")
    state = tmp_path / "state"
    current: Settings = {
        "id": 1,
        "fields": [{"name": "password", "privacy": "password", "value": "*****"}],
    }
    desired: Settings = {"secretFiles": {"password": str(source)}}
    credentials = Credentials(state, b"key")

    with pytest.raises(ValueError, match="secretFiles"):
        provider_settings("test", current, {"fields": {"password": "bad"}}, credentials)

    change = provider_settings("test", current, desired, credentials)
    assert named_fields(change)["password"]["value"] == "first-secret"
    assert not state.exists()
    assert provider_settings("test", current, desired, credentials, verify=True) == {
        "fields": current["fields"]
    }
    credentials.save()
    assert "first-secret" not in state.read_text()

    unchanged = provider_settings("test", current, desired, Credentials(state, b"key"))
    assert unchanged["fields"] == current["fields"]
    source.write_text("rotated")
    change = provider_settings("test", current, desired, Credentials(state, b"key"))
    assert named_fields(change)["password"]["value"] == "rotated"
