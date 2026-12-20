from apinix.reconcile import Settings
from apinix.servarr.formats import format_settings


def test_merge_specifications() -> None:
    template = {"implementation": "Title", "fields": [{"name": "value"}]}
    current: Settings = {"specifications": [{"name": "other", "fields": []}]}
    spec = {"implementation": "Title", "fields": {"value": "match"}}
    desired: Settings = {"specifications": {"rule": spec}}
    result = format_settings(current, desired, [template])
    assert result == {
        "specifications": [
            {"name": "other", "fields": []},
            {
                "name": "rule",
                "implementation": "Title",
                "fields": [{"name": "value", "value": "match"}],
            },
        ]
    }
    assert format_settings(result, desired, []) == result
