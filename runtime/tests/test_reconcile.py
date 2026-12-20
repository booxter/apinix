from dataclasses import dataclass

import pytest

from apinix.reconcile import Resource, Settings, plan_settings


def reconcile(resource: Resource, desired: Settings, *, preview: bool) -> list[str]:
    plan = plan_settings(resource, desired)
    if not preview:
        plan.apply()
    return plan.changes


@dataclass
class Server:
    state: Settings
    writes: int = 0
    ignore_changes: bool = False

    def read(self) -> Settings:
        return self.state.copy()

    def write(self, settings: Settings) -> None:
        self.writes += 1
        if not self.ignore_changes:
            self.state = settings


def test_partial_update_and_drift() -> None:
    server = Server({"enabled": True, "other": 1})
    desired: Settings = {"enabled": False}

    assert reconcile(server, desired, preview=True) == ["enabled"]
    assert server.writes == 0

    assert reconcile(server, desired, preview=False) == ["enabled"]
    assert server.state == {"enabled": False, "other": 1}
    assert reconcile(server, desired, preview=False) == []
    assert server.writes == 1

    server.state.update(enabled=True, other=2)
    reconcile(server, desired, preview=False)
    assert server.state == {"enabled": False, "other": 2}


def test_ignored_update() -> None:
    server = Server({}, ignore_changes=True)
    with pytest.raises(ValueError, match="enabled"):
        reconcile(server, {"enabled": True}, preview=False)


def test_nested_settings_preserve_siblings_and_replace_lists() -> None:
    server = Server({"video": {"threads": 2, "codecs": ["a", "b"]}})
    desired: Settings = {"video": {"codecs": ["a"]}}
    assert reconcile(server, desired, preview=False) == ["video"]
    assert server.state == {"video": {"threads": 2, "codecs": ["a"]}}
    assert reconcile(server, desired, preview=False) == []
    assert server.writes == 1
