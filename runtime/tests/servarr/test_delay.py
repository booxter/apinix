import pytest

from apinix.reconcile import Settings
from apinix.servarr.delay import ranked_profiles


def test_only_explicitly_ranked_profiles_move() -> None:
    profiles: dict[str, Settings] = {
        "last": {"tagNames": ["bulk"], "order": 2},
        "default": {"tags": []},
        "first": {"tags": [3], "order": 1},
        "other": {"tags": [4]},
    }
    assert ranked_profiles(profiles) == ["first", "last"]


@pytest.mark.parametrize(
    "entries",
    [
        {"default": {"tags": [], "order": 1}},
        {"gap": {"tags": [2], "order": 2}},
        {"a": {"tags": [1], "order": 1}, "b": {"tags": [2], "order": 1}},
    ],
)
def test_reject_invalid_order(entries: dict[str, Settings]) -> None:
    with pytest.raises(ValueError):
        ranked_profiles(entries)
