import pytest

from apinix.choices import choice_names, resolve_choice


def test_mixed_choices_require_only_selected_names_to_be_unique() -> None:
    names = choice_names(
        [
            {"name": "HD", "value": 2},
            {"name": "HD", "value": 4},
            {"name": "SD", "value": 8},
        ]
    )
    assert resolve_choice("profiles", ["SD", 4, 2], names) == [8, 4, 2]
    for invalid in ("HD", "sd", "missing"):
        with pytest.raises(ValueError, match="unknown or ambiguous"):
            resolve_choice("profiles", invalid, names)
