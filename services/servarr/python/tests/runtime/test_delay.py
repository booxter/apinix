import pytest

from apinix.reconcile import Settings
from apinix_servarr.runtime.delay import ranked_profiles


def test_only_explicitly_ranked_profiles_move() -> None:
    profiles: dict[str, Settings] = {
        "last": {"tagNames": ["bulk"], "order": 2},
        "default": {"tags": []},
        "first": {"tags": [3], "order": 1},
        "other": {"tags": [4]},
    }
    assert ranked_profiles(profiles) == ["first", "last"]


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({"default": {"tags": [], "order": 1}}, "default profile"),
        ({"gap": {"tags": [2], "order": 2}}, "without gaps"),
        (
            {"a": {"tags": [1], "order": 1}, "b": {"tags": [2], "order": 1}},
            "unique positive integers",
        ),
    ],
)
def test_reject_invalid_order(entries: dict[str, Settings], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ranked_profiles(entries)
