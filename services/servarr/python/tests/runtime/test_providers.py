import json
import os
from pathlib import Path

import pytest

from apinix.manifest import load_collection
from apinix.masked import Credentials, MaskedFields
from apinix.reconcile import Settings
from apinix.templates import merge_fields, select_template
from apinix_core.contract import FieldLayout
from apinix_servarr.runtime.providers import (
    check_field,
    named_fields,
    tracker_templates,
)

layout: FieldLayout = {
    "selector": "implementation",
    "fields": "fields",
    "name": "name",
    "value": "value",
    "secrets": "secretFiles",
}


@pytest.mark.parametrize(
    "path", sorted(Path(os.environ["SERVARR_SCHEMAS"]).glob("prowlarr/*/v1.json"))
)
@pytest.mark.parametrize("label", ["Other", "Other/Misc", "Other/Hashed", "Unknown"])
def test_download_client_requires_unique_category_names(path: Path, label: str) -> None:
    spec = json.loads(path.read_bytes())["resources"]["downloadclient"]
    group = {"categories": ["Movies", label], "clientCategory": "films"}
    with pytest.raises(ValueError, match=r"categories\.0\.categories\.1"):
        load_collection("downloadclient", spec, {"local": {"categories": [group]}})


def provider_settings(
    label: str,
    current: Settings,
    desired: Settings,
    credentials: Credentials,
    *,
    verify: bool = False,
) -> Settings:
    return merge_fields(
        layout,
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
    base = select_template(layout, [template], desired)
    credentials = Credentials(None, b"key")
    updated = provider_settings("test", base, desired, credentials)
    fields = named_fields(updated)
    assert fields["enabled"]["value"] is True
    assert fields["other"]["value"] == 42
    assert "value" not in named_fields(template)["enabled"]

    with pytest.raises(ValueError, match="ambiguous"):
        select_template(layout, [template, template], desired)
    with pytest.raises(ValueError, match="Unknown"):
        provider_settings("test", base, {"fields": {"typo": 1}}, credentials)
    with pytest.raises(TypeError, match="boolean"):
        provider_settings("test", base, {"fields": {"enabled": 1}}, credentials)


def test_indexer_requires_an_explicit_template_when_ambiguous() -> None:
    tracker = {"implementation": "Newznab", "name": "Example"}
    generic = tracker | {"name": "Generic Newznab"}
    desired: Settings = {"implementation": "Newznab"}
    with pytest.raises(ValueError, match="templateName"):
        select_template(layout, [tracker, generic], desired, narrow=tracker_templates)

    desired["templateName"] = "Example"
    indexer: FieldLayout = {**layout, "templateSelector": "templateName"}
    base = select_template(
        indexer, [tracker, generic], desired, narrow=tracker_templates
    )
    assert base == tracker
    assert merge_fields(indexer, base, desired) == {"implementation": "Newznab"}
    with pytest.raises(ValueError, match="Missing"):
        select_template(indexer, [generic], desired, narrow=tracker_templates)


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
        select_template(layout, templates, desired, narrow=tracker_templates)
        == templates[1]
    )
    desired["fields"] = {"definitionFile": "missing"}
    with pytest.raises(ValueError, match="Missing"):
        select_template(layout, templates, desired, narrow=tracker_templates)


def test_public_text_field_follows_template_privacy() -> None:
    provider: Settings = {"fields": [{"name": "apiKey", "privacy": "normal"}]}
    result = provider_settings(
        "test", provider, {"fields": {"apiKey": "public"}}, Credentials(None, b"key")
    )
    assert named_fields(result)["apiKey"]["value"] == "public"


def test_private_partial_update_uses_live_privacy(tmp_path: Path) -> None:
    state = tmp_path / "state"
    current: Settings = {
        "id": 1,
        "fields": [{"name": "token", "type": "password", "value": "*****"}],
    }

    def update(value: str) -> object:
        credentials = Credentials(state, b"key")
        result = merge_fields(
            layout,
            current,
            {"fields": {"token": value}},
            check_field,
            masked=MaskedFields(
                label="test",
                identifier=1,
                credentials=credentials,
                verify=False,
                private=True,
            ),
        )
        credentials.save()
        return named_fields(result)["token"]["value"]

    assert update("first") == "first"
    assert update("first") == "*****"
    assert update("second") == "second"
    assert "test" not in state.read_text()
    assert "second" not in state.read_text()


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
    credentials = Credentials(state, b"key")
    change = provider_settings("test", current, desired, credentials)
    assert named_fields(change)["password"]["value"] == "rotated"
    credentials.save()

    unchanged = provider_settings("test", current, desired, Credentials(state, b"key"))
    assert unchanged["fields"] == current["fields"]
