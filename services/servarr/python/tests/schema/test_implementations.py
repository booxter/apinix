import pytest

from apinix_servarr.schema.implementations import implementations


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
    assert implementations([{"implementation": "Test", "fields": fields}]) == {
        "Test": {
            "url": {"type": "string"},
            "port": {"type": "integer"},
            "ratio": {"type": "number"},
            "count": {"type": "integer"},
            "enabled": {"type": "boolean"},
            "tags": {"type": "array", "items": {"type": "any"}},
            "server": {"type": "any"},
            "apiKey": {"type": "secret"},
            "password": {"type": "secret"},
            "key": {"type": "secret"},
        }
    }


def test_presets_share_one_contract() -> None:
    field = {"name": "url", "type": "url"}
    first = {"implementation": "Tracker", "fields": [field]}
    second = first | {"fields": [field | {"value": "https://example.org"}]}
    assert implementations([first, second]) == {"Tracker": {"url": {"type": "string"}}}
    with pytest.raises(ValueError, match="disagree"):
        implementations([first, second | {"fields": []}])
    with pytest.raises(ValueError, match="duplicate"):
        implementations([first | {"fields": [field, field]}])


def test_static_choices_and_array_shapes() -> None:
    choices = [{"name": "Enabled", "value": 1}, {"name": "Off", "value": 3}]
    select = {"type": "select", "selectOptions": choices}
    fields = [
        select | {"name": "mode", "value": 0, "helpText": "Choose one."},
        select | {"name": "modes", "value": []},
        {"name": "genres", "type": "tag"},
        {"name": "ids", "type": "textbox", "value": [20, 21]},
        {"name": "server", "type": "select", "selectOptionsProviderAction": "lookup"},
    ]
    result = implementations([{"implementation": "Test", "fields": fields}])["Test"]
    item = {"type": "integer", "enum": [1, 3], "enumNames": ["Enabled", "Off"]}
    assert result["mode"] == item | {"description": "Choose one."}
    assert result["modes"] == {"type": "array", "items": item}
    assert result["genres"]["items"] == {"type": "string"}
    assert result["ids"]["items"] == {"type": "integer"}
    assert result["server"] == {"type": "any"}


def test_condition_without_fields() -> None:
    assert implementations([{"implementation": "Monitored", "fields": []}]) == {
        "Monitored": {}
    }


def test_tag_picker_is_distinct_from_a_list_of_tags() -> None:
    fields = [
        {"name": "tag", "type": "seriesTag", "value": 0},
        {"name": "names", "type": "tag"},
    ]
    result = implementations([{"implementation": "Test", "fields": fields}])["Test"]
    assert result["tag"] == {"type": "integer", "reference": "tag"}
    assert result["names"] == {"type": "array", "items": {"type": "string"}}
