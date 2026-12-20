import pytest

from apinix_schema.servarr.implementations import implementations


def test_implementation_fields() -> None:
    fields = [
        {"name": "url", "type": "url"},
        {"name": "port", "type": "textbox", "value": 80},
        {"name": "ratio", "type": "number", "isFloat": True},
        {"name": "count", "type": "number"},
        {"name": "enabled", "type": "checkbox"},
        {"name": "tags", "type": "select", "value": []},
        {"name": "server", "type": "select"},
        {"name": "password", "type": "password"},
        {"name": "key", "type": "textbox", "privacy": "apiKey", "value": "private"},
    ]
    assert implementations([{"implementation": "Test", "fields": fields}]) == {
        "Test": {
            "url": "string",
            "port": "integer",
            "ratio": "number",
            "count": "integer",
            "enabled": "boolean",
            "tags": "array",
            "server": "any",
            "password": "secret",
            "key": "secret",
        }
    }


def test_presets_share_one_contract() -> None:
    field = {"name": "url", "type": "url"}
    first = {"implementation": "Tracker", "fields": [field]}
    second = first | {"fields": [field | {"value": "https://example.org"}]}
    assert implementations([first, second]) == {"Tracker": {"url": "string"}}
    with pytest.raises(ValueError, match="disagree"):
        implementations([first, second | {"fields": []}])
    with pytest.raises(ValueError, match="duplicate"):
        implementations([first | {"fields": [field, field]}])
