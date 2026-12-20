import pytest

from apinix.contract import Variant
from apinix.variants import merge_fields, select_template

variant: Variant = {
    "discriminator": "kind",
    "fields": "parameters",
    "name": "key",
    "value": "data",
    "omit": ["examples"],
}


def test_template_selection() -> None:
    template = {"kind": "one", "examples": [], "defaults": True}
    assert select_template(variant, [template, {"kind": "two"}], {"kind": "one"}) == {
        "kind": "one",
        "defaults": True,
    }
    for templates in ([], [template, template]):
        with pytest.raises(ValueError, match="ambiguous"):
            select_template(variant, templates, {"kind": "one"})


def test_named_fields_preserve_siblings() -> None:
    original = {"key": "color", "data": "blue", "required": True}
    other = {"key": "size", "data": 4}
    current = {"parameters": [original, other]}
    updated = merge_fields(variant, current, {"parameters": {"color": "green"}})
    assert updated == {
        "parameters": [{"key": "color", "data": "green", "required": True}, other]
    }
    assert original["data"] == "blue"
    with pytest.raises(ValueError, match="Unknown"):
        merge_fields(variant, current, {"parameters": {"typo": "green"}})
