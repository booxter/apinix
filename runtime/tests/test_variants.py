import pytest

from apinix.contract import Variant
from apinix.variants import select_template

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
