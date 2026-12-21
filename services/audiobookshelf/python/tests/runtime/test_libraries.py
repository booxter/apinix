import pytest

from apinix_audiobookshelf.runtime.libraries import folders


def test_keep_undeclared_folders_and_remove_only_named_paths() -> None:
    first = {"id": "1", "fullPath": "/first"}
    second = {"id": "2", "fullPath": "/second"}
    third = {"fullPath": "/third"}
    current: dict[str, object] = {"folders": [first, second]}
    desired: dict[str, object] = {"folders": [third], "removeFolders": ["/first"]}
    assert folders(current, desired) == [second, third]
    with pytest.raises(ValueError, match="safely"):
        folders(current, {"removeFolders": ["/first", "/second"]})
