import pytest

from apinix.reconcile import Settings
from apinix.servarr.formats import apply_scores, format_settings


def test_merge_specifications() -> None:
    template = {"implementation": "Title", "fields": [{"name": "value"}]}
    current: Settings = {"specifications": [{"name": "other", "fields": []}]}
    spec = {"implementation": "Title", "fields": {"value": "match"}}
    desired: Settings = {"specifications": {"rule": spec}}
    result = format_settings(current, desired, [template])
    assert result == {
        "specifications": [
            {"name": "other", "fields": []},
            {
                "name": "rule",
                "implementation": "Title",
                "fields": [{"name": "value", "value": "match"}],
            },
        ]
    }
    assert format_settings(result, desired, []) == result


def test_scores_preserve_unmanaged_formats() -> None:
    other = {"format": 1, "name": "other", "score": 20}
    current: Settings = {"formatItems": [other]}
    scores: Settings = {"new": -10}
    assert apply_scores(current, scores, {"new": {"id": 2}}) == [
        other,
        {"format": 2, "name": "new", "score": -10},
    ]
    with pytest.raises(ValueError, match="Unknown"):
        apply_scores(current, scores, {})
