import pytest

from apinix.records import merge_entries


def test_merge_reordered_entries() -> None:
    current = [{"kind": "a", "x": 1}, {"kind": "b", "x": 2}, {"kind": "c"}]
    desired = [{"kind": "b"}, {"kind": "a", "x": 3}]
    assert merge_entries(current, desired, "kind") == [
        {"kind": "b", "x": 2},
        {"kind": "a", "x": 3},
    ]


def test_ambiguous_entries() -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        merge_entries([], [{"kind": "a"}, {"kind": "a"}], "kind")
