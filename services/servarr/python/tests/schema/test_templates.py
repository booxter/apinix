import json
import os
from pathlib import Path

import pytest
from openapi_schema_validator import OAS30Validator

from apinix_core.model import FieldsByImplementation
from apinix_servarr.schema.openapi import discover
from apinix_servarr.schema.templates import describe_templates, fields_by_implementation


@pytest.mark.parametrize(
    "capture",
    sorted(Path(os.environ["SERVARR_UPSTREAM"]).glob("*/*/v*/templates.json")),
)
def test_template_responses(capture: Path) -> None:
    api = discover(capture.parent)
    paths = api["paths"]
    assert isinstance(paths, dict)
    for path, response in json.loads(capture.read_bytes()).items():
        content = paths[path]["get"]["responses"]["200"]["content"]
        schema = content["application/json"]["schema"]
        OAS30Validator({"components": api["components"], **schema}).validate(response)


@pytest.mark.parametrize(
    ("capture", "route"),
    [
        (capture, route)
        for filename, route in (
            ("languages.json", "language"),
            ("locales.json", "localization/options"),
        )
        for capture in sorted(
            Path(os.environ["SERVARR_UPSTREAM"]).glob(f"*/*/v*/{filename}")
        )
    ],
)
def test_language_response(capture: Path, route: str) -> None:
    api = discover(capture.parent)
    paths = api["paths"]
    assert isinstance(paths, dict)
    operation = paths[f"/api/{capture.parent.name}/{route}"]["get"]
    media = operation["responses"]["200"]["content"]["application/json"]
    assert media["example"] == json.loads(capture.read_bytes())
    OAS30Validator({"components": api["components"], **media["schema"]}).validate(
        media["example"]
    )


def project(data: object) -> FieldsByImplementation:
    return fields_by_implementation(describe_templates(data))


def test_implementation_fields() -> None:
    fields = [
        {"name": "url", "type": "url"},
        {"name": "port", "type": "textbox", "value": 80},
        {"name": "ratio", "type": "number", "isFloat": True},
        {"name": "count", "type": "number"},
        {"name": "enabled", "type": "checkbox"},
        {"name": "tags", "type": "select", "value": []},
        {"name": "server", "type": "select"},
        {"name": "apiKey", "type": "textbox", "privacy": "normal"},
        {"name": "password", "type": "password"},
        {"name": "key", "type": "textbox", "privacy": "apiKey", "value": "private"},
    ]
    assert project([{"implementation": "Test", "fields": fields}]) == {
        "Test": {
            "url": {"type": "string"},
            "port": {"type": "any"},
            "ratio": {"type": "number"},
            "count": {"type": "integer"},
            "enabled": {"type": "boolean"},
            "tags": {"type": "any"},
            "server": {"type": "any"},
            "apiKey": {"type": "any"},
            "password": {"type": "secret"},
            "key": {"type": "secret"},
        }
    }


def test_presets_share_one_contract() -> None:
    field = {"name": "url", "type": "url"}
    first = {"implementation": "Tracker", "fields": [field]}
    second = first | {"fields": [field | {"value": "https://example.org"}]}
    assert project([first, second]) == {"Tracker": {"url": {"type": "string"}}}
    with pytest.raises(ValueError, match="disagree"):
        project([first, second | {"fields": []}])
    with pytest.raises(ValueError, match="duplicate"):
        project([first | {"fields": [field, field]}])


def test_select_action_is_part_of_the_template_contract() -> None:
    field = {"name": "tags", "type": "select", "selectOptionsProviderAction": "lookup"}
    provider = {"implementation": "Test", "fields": [field]}
    schema = OAS30Validator(describe_templates([provider]))
    assert schema.is_valid(provider)
    changed = field | {"selectOptionsProviderAction": "other"}
    assert not schema.is_valid(provider | {"fields": [changed]})


def test_choices_do_not_infer_cardinality_from_defaults() -> None:
    choices = [{"name": "Enabled", "value": 1}, {"name": "Off", "value": 3}]
    select = {"type": "select", "selectOptions": choices}
    fields = [
        select | {"name": "mode", "value": 0, "helpText": "Choose one."},
        select | {"name": "modes", "value": []},
        {"name": "genres", "type": "tag"},
        {"name": "ids", "type": "textbox", "value": [20, 21]},
        {"name": "server", "type": "select", "selectOptionsProviderAction": "lookup"},
    ]
    result = project([{"implementation": "Test", "fields": fields}])["Test"]
    item = {"type": "any", "selectOptions": choices}
    assert result["mode"] == item | {"description": "Choose one."}
    assert result["modes"] == item
    assert result["genres"]["items"] == {"type": "string"}
    assert result["ids"] == {"type": "any"}
    assert result["server"] == {"type": "any"}


def test_condition_without_fields() -> None:
    assert project([{"implementation": "Monitored", "fields": []}]) == {"Monitored": {}}


def test_tag_picker_is_distinct_from_a_list_of_tags() -> None:
    fields = [
        {"name": "tag", "type": "seriesTag", "value": 0},
        {"name": "names", "type": "tag"},
    ]
    result = project([{"implementation": "Test", "fields": fields}])["Test"]
    assert result["tag"] == {"type": "integer", "reference": "tag"}
    assert result["names"] == {"type": "array", "items": {"type": "string"}}
