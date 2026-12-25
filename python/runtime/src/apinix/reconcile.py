from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

type Settings = dict[str, object]


class Resource(Protocol):
    def read(self) -> Settings: ...
    def write(self, settings: Settings) -> None: ...


def overlay(current: Settings, desired: Settings) -> Settings:
    """Preserve omitted object properties. Lists declare their full membership."""
    result = current.copy()
    for name, value in desired.items():
        previous = current.get(name)
        if isinstance(previous, dict) and isinstance(value, dict):
            result[name] = overlay(previous, value)
        else:
            result[name] = value
    return result


def changed_fields(current: Settings, merged: Settings) -> list[str]:
    return sorted(name for name, value in merged.items() if current.get(name) != value)


def differences(current: Settings, desired: Settings) -> list[str]:
    return changed_fields(current, overlay(current, desired))


@dataclass
class SettingsPlan:
    resource: Resource
    desired: Settings
    changes: list[str]
    body: Settings
    prepare: Callable[[Settings, Settings], Settings] | None

    def apply(self) -> None:
        if not self.changes:
            return
        self.resource.write(self.body)

        # Recalculate against server defaults for newly created list entries.
        actual = self.resource.read()
        expected = self.prepare(actual, self.desired) if self.prepare else self.desired
        remaining = differences(actual, expected)
        if remaining:
            raise ValueError(f"Settings differ after update: {', '.join(remaining)}")


def plan_settings(
    resource: Resource,
    desired: Settings,
    prepare: Callable[[Settings, Settings], Settings] | None = None,
    *,
    partial: bool = False,
) -> SettingsPlan:
    current = resource.read()
    fields = prepare(current, desired) if prepare else desired
    merged = overlay(current, fields)
    changes = changed_fields(current, merged)
    # Partial endpoints receive only managed values, including within nested objects.
    body = {key: fields[key] for key in changes} if partial else merged
    return SettingsPlan(resource, desired, changes, body, prepare)
