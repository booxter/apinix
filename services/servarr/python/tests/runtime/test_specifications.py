from typing import TYPE_CHECKING

from apinix.templates import merge_group
from apinix_core.contract import FieldLayout

if TYPE_CHECKING:
    from apinix.reconcile import Settings

layout: FieldLayout = {
    "selector": "implementation",
    "fields": "fields",
    "name": "name",
    "value": "value",
    "member": "name",
    "group": "specifications",
    "omit": ["presets"],
}


def test_merge_specifications() -> None:
    template = {"implementation": "Title", "fields": [{"name": "value"}]}
    current: Settings = {"specifications": [{"name": "other", "fields": []}]}
    spec = {"implementation": "Title", "fields": {"value": "match"}}
    desired: Settings = {"specifications": {"rule": spec}}
    result = merge_group(layout, current, desired, [template])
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
    assert merge_group(layout, result, desired, []) == result
