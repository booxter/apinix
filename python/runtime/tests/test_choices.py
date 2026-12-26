import pytest

from apinix.choices import choice_names, resolve_choice, resolve_choices
from apinix.reconcile import Settings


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


def test_one_inventory_for_related_fields() -> None:
    fields = {
        "profile": {
            "type": "string",
            "dynamicChoices": {"source": "profiles", "field": "id"},
        },
        "other": {"type": "array", "dynamicChoices": {"source": "profiles"}},
    }
    ids = iter([42, 43])

    def load(_source: str) -> list[Settings]:
        return [{"name": "HD", "value": next(ids)}]

    desired: Settings = {"profile": "HD", "other": [4, "HD"]}
    assert resolve_choices(fields, desired, load) == {
        "profile": "HD",
        "id": 42,
        "other": [4, 42],
    }
    assert resolve_choices(fields, desired, load)["id"] == 43
    explicit: Settings = {"profile": "HD", "id": 5, "other": 9}
    assert resolve_choices(fields, explicit, load) == {**explicit, "other": [9]}
    assert resolve_choices(fields, {"other": []}, load) == {"other": []}
