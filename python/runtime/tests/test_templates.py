from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from apinix.masked import Credentials, MaskedFields
from apinix.templates import merge_fields, select_template
from apinix_core.contract import FieldLayout

if TYPE_CHECKING:
    from apinix.reconcile import Settings

layout: FieldLayout = {
    "selector": "kind",
    "fields": "parameters",
    "name": "key",
    "value": "data",
    "omit": ["examples"],
}


def test_template_selection() -> None:
    template = {"kind": "one", "examples": [], "defaults": True}
    assert select_template(layout, [template, {"kind": "two"}], {"kind": "one"}) == {
        "kind": "one",
        "defaults": True,
    }
    for templates in ([], [template, template]):
        with pytest.raises(ValueError, match="ambiguous"):
            select_template(layout, templates, {"kind": "one"})


def test_named_fields_preserve_siblings() -> None:
    original = {"key": "color", "data": "blue", "required": True}
    other = {"key": "size", "data": 4}
    current: Settings = {"parameters": [original, other]}
    updated = merge_fields(layout, current, {"parameters": {"color": "green"}})
    assert updated == {
        "parameters": [{"key": "color", "data": "green", "required": True}, other]
    }
    assert original["data"] == "blue"
    with pytest.raises(ValueError, match="Unknown"):
        merge_fields(layout, current, {"parameters": {"typo": "green"}})


def test_secret_never_sent_in_a_public_field(tmp_path: Path) -> None:
    spec: FieldLayout = {**layout, "secrets": "files"}
    credentials = Credentials(tmp_path / "state", b"key")
    current: Settings = {"parameters": [{"key": "token", "data": "masked"}]}
    with pytest.raises(ValueError, match="credential field"):
        merge_fields(
            spec,
            current,
            {"parameters": {"token": "x"}, "files": {"token": str(tmp_path / "token")}},
            masked=MaskedFields(
                credentials=credentials, label="sample", identifier=1, verify=False
            ),
        )
