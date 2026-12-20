from apinix.reconcile import Settings
from apinix.servarr.specifications import specification_settings


def test_merge_specifications() -> None:
    template = {"implementation": "Title", "fields": [{"name": "value"}]}
    current: Settings = {"specifications": [{"name": "other", "fields": []}]}
    spec = {"implementation": "Title", "fields": {"value": "match"}}
    desired: Settings = {"specifications": {"rule": spec}}
    result = specification_settings(current, desired, [template])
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
    assert specification_settings(result, desired, []) == result
