from pathlib import Path

import pytest

from apinix.masked import Credentials, MaskedFields
from apinix.reconcile import Settings
from apinix.variants import merge_fields, select_template
from apinix_core.contract import Variant
from apinix_servarr.runtime.providers import (
    check_field,
    named_fields,
    tracker_templates,
)

variant: Variant = {
    "discriminator": "implementation",
    "fields": "fields",
    "name": "name",
    "value": "value",
    "secrets": "secretFiles",
}


def provider_settings(
    label: str,
    current: Settings,
    desired: Settings,
    credentials: Credentials,
    *,
    verify: bool = False,
) -> Settings:
    return merge_fields(
        variant,
        current,
        desired,
        check_field,
        masked=MaskedFields(
            label=label,
            credentials=credentials,
            identifier=current.get("id"),
            verify=verify,
        ),
    )


def test_provider_template() -> None:
    template: Settings = {
        "implementation": "One",
        "fields": [
            {"name": "enabled", "type": "checkbox"},
            {"name": "other", "value": 42},
        ],
    }
    desired: Settings = {"implementation": "One", "fields": {"enabled": True}}
    base = select_template(variant, [template], desired)
    credentials = Credentials(None, b"key")
    updated = provider_settings("test", base, desired, credentials)
    fields = named_fields(updated)
    assert fields["enabled"]["value"] is True
    assert fields["other"]["value"] == 42
    assert "value" not in named_fields(template)["enabled"]

    with pytest.raises(ValueError, match="ambiguous"):
        select_template(variant, [template, template], desired)
    with pytest.raises(ValueError, match="Unknown"):
        provider_settings("test", base, {"fields": {"typo": 1}}, credentials)
    with pytest.raises(TypeError, match="boolean"):
        provider_settings("test", base, {"fields": {"enabled": 1}}, credentials)


def test_generic_indexer_excludes_tracker_presets() -> None:
    tracker = {"implementation": "Newznab", "name": "Example"}
    generic = tracker | {"name": "Generic Newznab"}
    desired: Settings = {"implementation": "Newznab"}
    assert (
        select_template(variant, [tracker, generic], desired, narrow=tracker_templates)
        == generic
    )
    with pytest.raises(ValueError, match="ambiguous"):
        select_template(variant, [tracker, generic], desired)


def test_indexer_base_template_uses_definition_name() -> None:
    base = {
        "implementation": "TorrentRssIndexer",
        "name": "RSS",
        "definitionName": "RSS",
    }
    preset = base | {"name": "Tracker"}
    desired: Settings = {"implementation": "TorrentRssIndexer"}
    assert (
        select_template(variant, [preset, base], desired, narrow=tracker_templates)
        == base
    )


def test_tracker_definition_selects_one_indexer() -> None:
    templates = [
        {
            "implementation": "Cardigann",
            "fields": [{"name": "definitionFile", "value": name}],
        }
        for name in ("one", "two")
    ]
    desired: Settings = {
        "implementation": "Cardigann",
        "fields": {"definitionFile": "two"},
    }
    assert (
        select_template(variant, templates, desired, narrow=tracker_templates)
        == templates[1]
    )
    desired["fields"] = {"definitionFile": "missing"}
    with pytest.raises(ValueError, match="Missing"):
        select_template(variant, templates, desired, narrow=tracker_templates)


def test_api_key_is_private_even_when_the_template_says_otherwise() -> None:
    provider: Settings = {"fields": [{"name": "apiKey", "privacy": "normal"}]}
    with pytest.raises(ValueError, match="secretFiles"):
        provider_settings(
            "test", provider, {"fields": {"apiKey": "bad"}}, Credentials(None, b"key")
        )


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
