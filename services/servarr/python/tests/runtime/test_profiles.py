from typing import TYPE_CHECKING

import pytest

from apinix_servarr.runtime.profiles import prepare_profile, profile_choices

if TYPE_CHECKING:
    from apinix.reconcile import Settings


def test_preserve_other_choices_and_resolve_group_cutoff() -> None:
    group = {"id": 5, "name": "HD", "items": [{"allowed": False}], "allowed": False}
    other = {"quality": {"id": 1, "name": "SD"}, "allowed": True}
    profile: Settings = {"items": [other, group]}
    change: Settings = {"items": [{"name": "HD", "allowed": True}], "cutoff": "HD"}
    assert profile_choices(profile, change) == {
        "cutoff": 5,
        "items": [other, group | {"allowed": True, "items": [{"allowed": True}]}],
    }
    assert group["allowed"] is False
    with pytest.raises(ValueError, match="Unknown cutoff"):
        profile_choices(profile, {"cutoff": "missing"})
    with pytest.raises(ValueError, match="duplicate"):
        profile_choices(profile, {"items": [{"name": "SD"}, {"name": "SD"}]})


def test_scores_preserve_unmanaged_formats() -> None:
    other = {"format": 1, "name": "other", "score": 20}
    current: Settings = {"formatItems": [other]}
    desired: Settings = {"scores": {"new": -10}}
    catalog = {"formats": {"new": 2}}

    def lookup(resource: str, name: str) -> int:
        return catalog[resource][name]

    result = prepare_profile(current, desired, {"scores": "formats"}, lookup)
    assert result["formatItems"] == [
        other,
        {"format": 2, "name": "new", "score": -10},
    ]
    assert current["formatItems"] == [other]
