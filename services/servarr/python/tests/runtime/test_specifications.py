from typing import TYPE_CHECKING

from apinix.variants import merge_group
from apinix_core.contract import Variant

if TYPE_CHECKING:
    from apinix.reconcile import Settings

variant: Variant = {
    "discriminator": "implementation",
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
    result = merge_group(variant, current, desired, [template])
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
    assert merge_group(variant, result, desired, []) == result
