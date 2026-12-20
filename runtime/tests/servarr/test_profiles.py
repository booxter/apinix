import pytest

from apinix.reconcile import Settings
from apinix.servarr.profiles import profile_settings


def test_preserve_other_choices_and_resolve_group_cutoff() -> None:
    group = {"id": 5, "name": "HD", "items": [{"allowed": False}], "allowed": False}
    other = {"quality": {"id": 1, "name": "SD"}, "allowed": True}
    profile: Settings = {"items": [other, group]}
    change: Settings = {"items": [{"name": "HD", "allowed": True}], "cutoff": "HD"}
    assert profile_settings(profile, change) == {
        "cutoff": 5,
        "items": [other, group | {"allowed": True, "items": [{"allowed": True}]}],
    }
    assert group["allowed"] is False
    with pytest.raises(ValueError, match="Unknown cutoff"):
        profile_settings(profile, {"cutoff": "missing"})
    with pytest.raises(ValueError, match="duplicate"):
        profile_settings(profile, {"items": [{"name": "SD"}, {"name": "SD"}]})
